# Recording Delivery Success Only After Verifying API-Specific Responses

## 1. Why is merely sending the request not enough?

A notification sender typically calls Slack via Incoming Webhooks or the Slack Web API. The fact that an HTTP client sent a request does not prove Slack accepted the notification. The request may be rejected due to token, scope, channel, payload, or rate-limit issues; the connection may also time out before the application receives a response.

Therefore, the `SENT` state must only be recorded after the application verifies the response according to the contract of the transport mechanism in use. The two common mechanisms confirm outcomes differently:

- **Slack Web API:** responses are JSON. For `chat.postMessage`, inspect the HTTP response, the `ok` field, and message metadata such as `channel` and `ts`.
- **Incoming Webhooks:** a typical success response is HTTP `200` with a plain-text body `ok`. Do not parse this body as Web API JSON.

Do not share a single response check across both transports. If a sender checks only HTTP 2xx, it might mark a Web API response with `ok: false` as successful, or accept a webhook response lacking the proper confirmation body.

## 2. Distinguishing three outcomes: accepted, delivered, and read

In a notification system, three levels must be clearly distinguished:

| Level | Meaning | Verifiable from send response? |
|---|---|---|
| `ACCEPTED` | Slack accepted the send operation per API contract | Yes, based on a valid response |
| `DELIVERED` | The notification reached devices or rendered for recipients | Cannot be concluded solely from the send-message response |
| `READ` | Recipients opened or read the content | Cannot be concluded solely from the send-message response |

In this lesson, `SENT` means Slack confirmed acceptance of the send operation. It does not mean every channel member received a push notification, saw the message, or read it. Notification preferences, mutes, Do Not Disturb settings, device states, and per-member access permissions all affect delivery experience.

If the product needs to know whether users read or handled an alert, a separate signal is required, such as an acknowledgement workflow or an in-app confirmation action. Never infer those states from HTTP status or `ok: true`.

## 3. Response contract of the Slack Web API

The Slack Web API typically returns a JSON envelope containing an `ok` field. Example success response for `chat.postMessage`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200",
  "message": {
    "type": "message",
    "text": "Billing API error rate increased",
    "ts": "1733834700.000200"
  }
}
```

For message-sending operations, `ok: true` indicates Slack accepted the request. `channel` and `ts` are critical references for the application to store history, build permalinks, or reply in a thread.

An API-level error response can still return HTTP `200`:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Consequently, **HTTP 200 does not mean a Web API call succeeded**. The application must read the JSON body and inspect `ok`. If `ok` is `false`, extract `error` to classify the failure; do not record `SENT` and do not treat the response as a success simply because the HTTP status is 2xx.

## 4. Verification criteria for `chat.postMessage`

For `chat.postMessage`, apply the following verification contract at the sender layer:

1. An HTTP response was received and its status is a protocol-level success response.
2. The body parses as valid JSON.
3. The `ok` field exists and has boolean value `true`.
4. The `channel` field has a valid value.
5. The `ts` field has a valid value referencing the newly created message.
6. The application persists the outcome in the delivery store before confirming completion.

When all conditions hold, the delivery can transition to `SENT` and save `channel_id` and `message_ts`. If the message is a reply, also save the original `thread_ts` used by the application.

If `ok: true` but `channel` or `ts` is missing, Slack acknowledged the operation yet the application lacks the metadata required to track the message under its internal contract. Do not resend immediately, as that could create a duplicate message. Record a state such as `ACKNOWLEDGED_UNTRACKED` or `NEEDS_RECONCILIATION`, save the sanitized response, and route to a reconciliation workflow.

Do not synthesize `ts` from the current clock, do not substitute `event_id` for `ts`, and do not cast timestamps to floating-point numbers. Preserve the exact timestamp string returned by Slack.

## 5. Verification criteria for Incoming Webhooks

Incoming Webhooks use a secret URL bound to a Slack app installation and a configured target channel. The application POSTs a JSON payload to this URL. Slack's typical success response is:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

The `ok` body is plain text, not a JSON object with an `ok` field. Therefore, do not parse this body with Jackson looking for `json.ok`.

A strict verification contract for a webhook sender is:

- Received a response from the endpoint.
- HTTP status is exactly `200` per the Incoming Webhooks contract.
- Body is non-null and, after trimming surrounding whitespace, equals exact `ok`.
- The application persisted the confirmation in delivery history.

Only when these conditions hold should a webhook delivery be marked `SENT`. If status is 4xx or 5xx, the body is empty, or the body contains anything other than `ok`, do not record success. Retain status, sanitized body, and error details needed for classification.

Standard webhook responses do not return `channel` and `ts` like `chat.postMessage`. Thus, a webhook delivery can be confirmed `SENT` with `slack_message_ts` left empty. If the system requires saving timestamps to thread replies or build permalinks, use the Web API or build a separate reconciliation flow.

## 6. Comparison table of verification by transport

| Check | Slack Web API (`chat.postMessage`) | Incoming Webhooks |
|---|---|---|
| Endpoint | Web API method endpoint | Provisioned Webhook URL |
| HTTP method | `POST` | `POST` |
| Request body | JSON | JSON |
| Success response body | JSON | Plain-text `ok` |
| Acceptance indicator | JSON `ok: true` | HTTP 200 and body `ok` |
| Error response | Can be HTTP 200 with `ok: false`; also HTTP errors such as 429 | Typically HTTP error with error-describing body |
| Channel ID in response | Present on successful `chat.postMessage` | Typically absent |
| Message `ts` in response | Present on successful `chat.postMessage` | Typically absent |
| Can reply using known timestamp | Yes, using `thread_ts` | No equivalent capability directly from webhook response |

The transport must be known before parsing the response. Do not try parsing a response as Web API JSON and silently fall back to plain-text body checking; that hides misconfigurations and blurs the verification contract.

## 7. Checking Web API responses with the Java Slack SDK

With the Java Slack SDK, `MethodsClient.chatPostMessage(...)` returns a method-specific response object. Check `isOk()` before reading result fields:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackWebApiSender {
    private final MethodsClient methods;

    public SlackWebApiSender(MethodsClient methods) {
        this.methods = methods;
    }

    public SentMessage send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new SlackApiRejectedException(response.getError());
        }

        String returnedChannel = response.getChannel();
        String messageTs = response.getTs();

        if (returnedChannel == null || returnedChannel.isBlank()
                || messageTs == null || messageTs.isBlank()) {
            throw new SlackAcknowledgementIncompleteException(
                "Slack acknowledged the call without message reference metadata"
            );
        }

        return new SentMessage(returnedChannel, messageTs);
    }
}

public record SentMessage(String channelId, String messageTs) {}
```

`SlackApiRejectedException` and `SlackAcknowledgementIncompleteException` are application-defined exceptions to separate API rejections from responses missing metadata. Real SDK exceptions such as `SlackApiException` or `IOException` must also be handled in the outer calling layer.

Never catch all exceptions and return `true`. If the SDK throws a transport error, the application has no confirmation response. Depending on the error type, the delivery becomes `RETRY_WAIT`, `FAILED`, or `UNKNOWN`; never mark `SENT`.

## 8. Checking Incoming Webhooks with Spring `RestClient`

For Incoming Webhooks, the application must verify both HTTP status and plain-text body. The snippet below illustrates calling via Spring `RestClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public class SlackWebhookSender {
    private final RestClient restClient;

    public SlackWebhookSender(RestClient restClient) {
        this.restClient = restClient;
    }

    public void send(String webhookUrl, Object payload) {
        ResponseEntity<String> response = restClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .toEntity(String.class);

        String body = response.getBody();
        boolean accepted = response.getStatusCode().value() == 200
            && body != null
            && "ok".equals(body.trim());

        if (!accepted) {
            throw new SlackWebhookRejectedException(
                "Incoming Webhook did not return the expected acknowledgement"
            );
        }
    }
}
```

In this example, `retrieve()` can throw exceptions for HTTP 4xx/5xx before returning `ResponseEntity`; those exceptions must be caught and classified in the orchestration layer. Never include `webhookUrl` in exception messages or logs because the URL contains a secret. To inspect error responses safely, use `onStatus(...)` or `exchange(...)` to read status and body.

`payload` should be a DTO or object serialized by Jackson. Do not construct JSON by string concatenation. Webhook URLs must be retrieved from a secret manager or credential store for an approved destination.

## 9. Do not share a single parser for both response types

A common design flaw is writing one `isSuccess(response)` helper across all transports that only checks HTTP status. This fails because Web API and Incoming Webhook bodies follow different contracts.

Define a unified application-level outcome while keeping transport-specific parsers separate:

```java
public enum SendOutcome {
    ACCEPTED,
    REJECTED,
    RETRYABLE,
    UNKNOWN,
    ACKNOWLEDGED_UNTRACKED
}

public record SendAcknowledgement(
    SendOutcome outcome,
    String channelId,
    String messageTs,
    String errorCode,
    Integer httpStatus
) {}
```

`SlackWebApiSender` is responsible for parsing JSON, checking `ok`, and extracting `channel` and `ts`. `SlackWebhookSender` is responsible for checking HTTP 200 and body `ok`. After verification, both translate their results into `SendAcknowledgement` so the delivery service updates state uniformly.

Never let the repository layer infer success simply because a sender method returned without throwing. Require senders to return an explicitly classified acknowledgement or throw typed exceptions so the delivery service can determine state accurately.

## 10. Response classification matrix

| Scenario | State to record | Next action |
|---|---|---|
| Web API HTTP 200, JSON `ok: true`, with `channel` and `ts` | `SENT` | Save message reference |
| Web API HTTP 200, JSON `ok: false` | `REJECTED` | Classify `error`, fix permissions or payload |
| Web API HTTP 429 | `RETRY_WAIT` | Honor `Retry-After` |
| Web API HTTP 5xx | `RETRYABLE` or `UNKNOWN` depending on evidence | Bounded retry; consider whether Slack already processed |
| Web API response `ok: true` but missing `channel` or `ts` | `ACKNOWLEDGED_UNTRACKED` | Do not resend immediately; reconcile metadata |
| Webhook HTTP 200, body `ok` | `SENT` | Save confirmation; do not assume `ts` exists |
| Webhook HTTP 200, body other than `ok` | `REJECTED` or `UNKNOWN` depending on content | Save sanitized body and investigate |
| Webhook HTTP 4xx | `REJECTED` | Check URL, payload, or configuration |
| Webhook HTTP 429 | `RETRY_WAIT` if endpoint returns rate limit | Honor `Retry-After` if present |
| Webhook HTTP 5xx | `RETRYABLE` or `UNKNOWN` | Bounded retry after assessing processing likelihood |
| Timeout or connection drop before receiving response | `UNKNOWN` if unable to determine whether request was processed | Reconcile before retrying |
| Serialization error before sending request | `FAILED` | Fix payload; do not retry unchanged payload |

Exact state codes depend on transport and evidence surfaced by the HTTP client. Unless it can be proven Slack did not process the request, never classify a timeout as "definitely not sent."

## 11. Persisting state after verifying the response

Processing order should separate network calls from database transactions:

1. Claim delivery and create a `STARTED` attempt in a short transaction.
2. Commit the transaction.
3. Call Slack via the selected transport.
4. Verify the response against the transport's contract.
5. Open a new transaction to persist the attempt outcome and delivery state.
6. Transition to `SENT` only when a valid acknowledgement is present.

Example update logic:

```java
switch (acknowledgement.outcome()) {
    case ACCEPTED -> deliveryRepository.markSent(
        deliveryId,
        acknowledgement.channelId(),
        acknowledgement.messageTs()
    );
    case ACKNOWLEDGED_UNTRACKED -> deliveryRepository.markNeedsReconciliation(
        deliveryId,
        "acknowledgement_missing_reference"
    );
    case RETRYABLE -> deliveryRepository.scheduleRetry(
        deliveryId,
        acknowledgement.errorCode(),
        retryPolicy.nextAttemptAt(acknowledgement)
    );
    case REJECTED -> deliveryRepository.markFailed(
        deliveryId,
        acknowledgement.errorCode()
    );
    case UNKNOWN -> deliveryRepository.markUnknown(
        deliveryId,
        acknowledgement.errorCode()
    );
}
```

This example uses `ACCEPTED` as the transport-verified outcome. If using a separate enum, you could name it `VERIFIED_SUCCESS`. The critical point is that only one branch may call `markSent`; other branches must never update state to `SENT`.

If the database fails to persist the outcome after Slack confirmed, the delivery must not be silently dropped. Emit logs/metrics with the correlation ID and let a recovery worker process the open attempt. Do not resend immediately because Slack may already have created the message.

## 12. Why must timeouts be `UNKNOWN`?

Timeouts can happen at several points:

- Before the client establishes a connection.
- While writing the request body.
- After Slack received and processed the request, before the response reaches the application.
- While reading the response or writing to the database.

Only cases with clear evidence that the request was never transmitted to Slack can be concluded as unsent. On a read timeout waiting for a response, the application generally does not know whether Slack created the message.

Example:

1. Sender dispatches `chat.postMessage`.
2. Slack creates the message and sends `ok: true`.
3. Connection drops before the application reads the JSON response.
4. Sender hits a timeout without `ts`.

If the sender marks `FAILED` and retries immediately, two messages can appear in the channel. If it marks `SENT` without a response, the application claims success without evidence. The appropriate state is `UNKNOWN`, followed by reconciliation per the designed workflow.

No self-assigned idempotency key is automatically guaranteed by the Slack Web API to eliminate duplicates for `chat.postMessage`. Database idempotency prevents creating duplicate logical deliveries, but does not turn two HTTP requests into a single Slack operation.

## 13. Handling HTTP 429 and `Retry-After`

When Slack returns HTTP 429, the application should read the `Retry-After` header if provided by the client. This is the minimum time to wait before resending the rate-limited request.

Rules:

- Do not retry earlier than Slack specifies.
- Record status 429 and the `Retry-After` value in attempt history.
- Set `next_attempt_at` to current time plus the wait duration.
- Optionally add jitter after the minimum time to prevent workers from retrying simultaneously.
- Cap total attempt counts and monitor backlog.

With the Java Slack SDK, understand the client's behavior. `AsyncMethodsClient` has built-in queuing and rate-limit handling; synchronous `MethodsClient` behaves differently. If the SDK automatically retries HTTP 429, do not add a separate independent retry loop without accounting for actual request counts and overall deadlines.

HTTP 429 does not mean the message was sent successfully. Never record `SENT` for a rate-limited attempt. Only if a subsequent attempt receives confirmation from Slack does the delivery transition to `SENT`.

## 14. Handling `ok: false` and business errors

The Web API can return `ok: false` with an error code. Examples:

| Error code | Common cause | Handling |
|---|---|---|
| `invalid_auth` | Token invalid or rejected | Check secrets and installation |
| `token_revoked` | Token has been revoked | Refresh credentials via OAuth workflow |
| `missing_scope` | Token lacks required scope | Grant proper scope and reinstall app if needed |
| `not_in_channel` | Bot has not joined the channel | Invite bot to channel or fix route |
| `channel_not_found` | Wrong channel ID or inaccessible | Check workspace and mapping |
| `is_archived` | Channel is archived | Disable route or select an approved target |
| `invalid_blocks` | Invalid Block Kit payload | Fix payload and test before resending |

These errors are not successes and must not be retried infinitely. Transition the delivery to `FAILED` or a state awaiting configuration fixes, persist the error code, and notify operators as appropriate.

For Incoming Webhooks, error bodies are typically plain text rather than JSON envelopes. Keep the parser separate and never coerce the body into `SlackApiResponse`.

## 15. Not losing evidence when database persistence fails

Slack may return a confirmation of success while the database temporarily fails to write `SENT`. This is a two-system synchronization failure:

- Slack accepted the message.
- The application has not saved the message reference or attempt outcome.

Risk-mitigation measures:

- Create a `STARTED` attempt before calling Slack.
- Persist the verified response to a durable event or recovery record if your architecture supports it.
- Retry the database write independently where possible; never call Slack again merely because the outcome-saving transaction failed.
- If the process crashes and the response cannot be recovered, move the stale attempt to `UNKNOWN` when its lease expires.
- Reconcile the message before issuing a new send request.

Do not hold a database transaction open while waiting on Slack. Long-held transactions cause database lock contention; moreover, rolling back a transaction cannot undo a message Slack already created.

## 16. Storing responses and logging safely

Persist only the data needed for traceability:

| Data | Web API | Incoming Webhooks |
|---|---|---|
| HTTP status | Yes | Yes |
| `ok` Boolean | Yes, from JSON body | No; acknowledgement body is text `ok` |
| `error` | Present when `ok: false` | May be error text, depending on response |
| `channel` | Present in successful `chat.postMessage` response | Typically absent |
| `ts` | Present in successful `chat.postMessage` response | Typically absent |
| Verbatim response body | Store only if needed, sanitized | Avoid storing verbatim if it may contain URLs or unnecessary data |

Logs should include `event_id`, `delivery_id`, `attempt_id`, transport, HTTP status, outcome, error code, and duration. Never log:

- Bot tokens or `Authorization` headers.
- Incoming Webhook URLs.
- Full payloads if they contain customer data or secrets.
- Temporary upload URLs or file bytes.
- Unsanitized exception messages that may contain credentials.

If response bodies must be stored for investigation, enforce size limits, secret redaction, access controls, and retention. Never turn logs into a credential store.

## 17. Example state machine for deliveries

A straightforward state model:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> SENT: Verified acknowledgement
    PROCESSING --> RETRY_WAIT: Confirmed retryable response
    PROCESSING --> FAILED: Permanent rejection
    PROCESSING --> UNKNOWN: Missing or ambiguous response
    PROCESSING --> ACKNOWLEDGED_UNTRACKED: ok true but reference missing
    RETRY_WAIT --> PROCESSING: Retry due
    UNKNOWN --> SENT: Reconciliation confirms message
    UNKNOWN --> RETRY_WAIT: Reconciliation proves safe retry
    UNKNOWN --> FAILED: Operator resolves as failed
    ACKNOWLEDGED_UNTRACKED --> SENT: Reference recovered
    ACKNOWLEDGED_UNTRACKED --> FAILED: Reconciliation finds invalid operation
    SENT --> [*]
    FAILED --> [*]
```

`ACKNOWLEDGED_UNTRACKED` is an optional state for cases where Slack confirms `ok: true` yet omits metadata the application requires to manage the message. For Incoming Webhooks, the absence of `channel` and `ts` is normal response behavior; never route webhooks into `ACKNOWLEDGED_UNTRACKED` solely because those two fields are absent.

## 18. Example unified sender with separate parsers

A common interface can let transports return verified acknowledgements:

```java
public interface SlackTransport {
    SendAcknowledgement send(DeliveryCommand command);
}
```

Each implementation has its own parsing logic:

```java
public final class WebApiTransport implements SlackTransport {
    // Parse JSON response, require ok == true,
    // and capture channel + ts for chat.postMessage.
}

public final class IncomingWebhookTransport implements SlackTransport {
    // Require HTTP 200 and plain-text body "ok".
    // Do not expect channel or ts in the response.
}
```

The delivery service receives only `SendAcknowledgement` and decides how to update the database. Consequently, it stays decoupled from JSON or plain-text body parsing details while still receiving unambiguous results to update delivery state.

Never allow an implementation to return `true` immediately after invoking the HTTP client. The method contract must guarantee response verification completed before returning `ACCEPTED`.

## 19. Testing response verification

Tests must cover success, rejection, and ambiguous branches:

1. Web API HTTP 200 with `ok: true`, `channel`, and `ts`: delivery transitions to `SENT` and persists references intact.
2. Web API HTTP 200 with `ok: false`: delivery does not transition to `SENT`.
3. Web API invalid JSON body: not treated as success.
4. Web API missing `channel` or `ts` after `ok: true`: transitions to reconciliation-needed state, does not retry blindly.
5. Web API HTTP 429: persists `Retry-After`, does not mark `SENT`, and does not retry early.
6. Webhook HTTP 200 body `ok`: delivery transitions to `SENT`.
7. Webhook HTTP 200 body other than `ok`: does not transition to `SENT`.
8. Webhook HTTP 4xx or 5xx: classifies error by status and body, not parsed as Web API JSON.
9. Webhook empty body: does not record success.
10. Timeout after request may have reached Slack: transitions to `UNKNOWN`.
11. Database error after Slack confirms: does not resend immediately; creates a recovery or reconciliation path.
12. Logs contain no tokens, webhook URLs, or sensitive data.

Use MockWebServer or WireMock to simulate statuses, headers, bodies, and timeouts. Parser unit tests should check exact webhook `ok` bodies and Web API `ok` JSON fields. Integration tests should use a test workspace, dedicated channel, and minimal-scope credentials.

## 20. Example end-to-end processing flow

Suppose `support-api` detects an incident and creates a delivery targeting `#support-alerts`.

1. Delivery is created with `status = PENDING` and a stable `idempotency_key`.
2. Worker claims the delivery, creates a `STARTED` attempt, and commits the transaction.
3. Sender selects the transport per configuration: Web API or Incoming Webhooks.
4. Transport sends the request and verifies the response against its contract.
5. If Web API returns `ok: true` with `channel` and `ts`, or webhook returns HTTP 200 with body `ok`, sender returns a success acknowledgement.
6. Delivery service records attempt `SUCCEEDED`, status `SENT`, and available response metadata.
7. If the response is rejected, service classifies the error and decides retry or `FAILED`.
8. If timed out or the response is inconclusive, service records `UNKNOWN` or reconciliation-needed; never marks `SENT`.

```mermaid
flowchart TD
    A[Claim delivery and record STARTED attempt] --> B[Select transport]
    B --> C{Web API or Webhook?}
    C -->|Web API| D[Parse JSON and check ok]
    C -->|Webhook| E[Check HTTP 200 and body ok]
    D --> F{Valid acknowledgement?}
    E --> F
    F -->|Yes| G[Save SENT and message reference if present]
    F -->|No| H[Classify rejected / retryable / unknown]
    H --> I[Update delivery and attempt history]
```

## 21. Common mistakes

- **Checking only HTTP 200:** Web API can return `ok: false` inside a JSON body.
- **Parsing Incoming Webhook bodies as JSON:** standard acknowledgement bodies are plain-text `ok`.
- **Using one parser for all transports:** the two mechanisms have different response contracts.
- **Marking `SENT` immediately after firing the request:** Slack has not yet acknowledged it.
- **Treating `ok: true` as recipient read confirmation:** it only confirms API acceptance of the send call.
- **Not saving Web API `channel` and `ts`:** loses message references and hinders thread replies.
- **Expecting webhooks to return `ts`:** standard webhook responses omit that metadata.
- **Retrying immediately after a timeout:** can create duplicate messages if Slack processed the request.
- **Treating all errors as retryable:** scope, token, channel, or payload errors require fixing the root cause.
- **Logging error bodies or webhook URLs:** risks leaking data or credentials.
- **Ignoring database errors after acknowledgement:** Slack accepted the message while internal history was not updated.

## 22. Implementation principles

Verify responses according to the exact transport: Web API requires JSON `ok: true` plus required message metadata; Incoming Webhooks require HTTP 200 plus plain-text body `ok`. Transition to `SENT` only after verifying the acknowledgement and persisting the required outcome in delivery history.

If Slack rejects the request, classify the error code and decide whether to fix configuration, retry, or stop. On timeout or insufficient evidence, keep `UNKNOWN` for reconciliation. Remember that `SENT` only signifies Slack accepted the send operation; it does not prove recipients were notified or read the content.

# Normalizing delivery results while preserving original error codes and diagnostics

A Slack notification system must answer three questions after every send attempt: did Slack accept the message, if it failed why, and what should happen next? If each adapter returns a different error type or merely throws a generic exception, the business layer struggles to decide retries, display statuses, and reconcile. Conversely, collapsing every error into an enum like FAILED strips away the original error code and the data needed to find the root cause.

In module SUPPORT_NOTIFICATION_SLACK, delivery results should be normalized at the application layer while preserving the original error codes returned by Slack or the transport layer. Normalized results let workers handle Slack Web API and Incoming Webhooks consistently; raw provider details let operations look up specific failures and distinguish permission, configuration, rate-limit, network, and undetermined-delivery cases.

## 1. Why not just return a boolean or generic exception?

A boolean method usually tells you only whether sending succeeded or failed:

~~~java
boolean send(String channelId, String message);
~~~

This approach loses critical information:

- Does not distinguish Slack accepting the message from the request never reaching Slack.
- Does not reveal whether the failure came from token, scope, channel, payload, or rate limits.
- Provides no Retry-After value to schedule the next attempt accurately.
- Loses original error codes such as channel_not_found or missing_scope.
- Lacks channel and ts to reference a successfully posted message.
- Makes analyzing failure rates by method, workspace, or destination difficult.

A generic exception like NotificationFailedException is also insufficient if it only carries a text message. Messages can change across SDK versions, locales, or formatting; they are not stable error codes for classification and aggregation.

Separate two layers of information:

1. **Application normalized result:** outcome state, failure category, retryability, and next action.
2. **Original provider details:** verbatim error code, HTTP status, retry header, request ID if present, and safe diagnostic attributes.

Do not force the business layer to understand every Slack error code, yet never discard that code during translation.

## 2. Distinguishing delivery attempt outcome from internal processing state

A successful response from Slack indicates Slack accepted the message-posting operation. It does not prove recipients viewed, read, or acted on the message.

Distinguish the outcome of a single provider call from the overall notification state:

| Concept | Example | Meaning |
|---|---|---|
| Delivery attempt outcome | ACCEPTED | Provider confirmed acceptance of the request |
| Delivery attempt outcome | REJECTED | Provider returned an explicit error |
| Delivery attempt outcome | NOT_SENT | Application knows the request was not transmitted to the provider |
| Delivery attempt outcome | UNKNOWN | Undetermined whether the provider processed the request |
| Notification state | PENDING | Waiting for a worker to process |
| Notification state | RETRY | Scheduled for another attempt |
| Notification state | SENT | Slack accepted and application stored the receipt |
| Notification state | FAILED | No longer auto-retried; requires fixing cause or intervention |
| Notification state | RECONCILE | Needs reconciliation because the delivery outcome is undetermined |

A send attempt may result in REJECTED while the notification moves to RETRY if the failure is a rate limit. Conversely, UNKNOWN should not be automatically treated as a failure for immediate retry because Slack may already have posted the message.

Notification states belong to the application's internal model. They are not status names returned by Slack.

## 3. Designing a normalized result model

Start with enums describing outcomes and failure categories:

~~~java
public enum DeliveryOutcome {
    ACCEPTED,
    REJECTED,
    NOT_SENT,
    UNKNOWN
}

public enum DeliveryFailureCategory {
    RATE_LIMITED,
    AUTHENTICATION,
    AUTHORIZATION,
    DESTINATION,
    INVALID_REQUEST,
    TRANSIENT_PROVIDER,
    TRANSPORT,
    UNKNOWN
}

public enum RetryDisposition {
    NEVER,
    AFTER_DELAY,
    RECONCILE_FIRST
}
~~~

The three enums answer three distinct questions:

- DeliveryOutcome: how did the provider call terminate?
- DeliveryFailureCategory: which failure group does the application attribute this to?
- RetryDisposition: should the worker retry, stop, or reconcile first?

Do not combine all three into one enum like FAILED_RATE_LIMITED, FAILED_AUTH, or FAILED_TIMEOUT. As failure categories grow, a combined enum bloats and conflates provider outcomes with operational decisions.

Provider details can live in a dedicated record:

~~~java
public record ProviderDiagnostic(
        String provider,
        String operation,
        String providerErrorCode,
        Integer httpStatus,
        String retryAfterHeader,
        String providerRequestId,
        Instant observedAt,
        Map<String, String> safeAttributes) {

    public ProviderDiagnostic {
        safeAttributes = safeAttributes == null
                ? Map.of()
                : Map.copyOf(safeAttributes);
    }
}
~~~

providerErrorCode is the verbatim string extracted from the parsed response, e.g., missing_scope. Do not replace it with an internal enum and drop the original string. retryAfterHeader preserves the raw header value for reconciliation; workers can parse it into a retry timestamp separately.

safeAttributes contains only filtered details such as HTTP method, API method, destination key, SDK version, or transport error type. Never place tokens, webhook URLs, Authorization headers, cookies, or full payloads in this map.

The complete result can be modeled as follows:

~~~java
public record DeliveryResult(
        String eventId,
        DeliveryOutcome outcome,
        DeliveryFailureCategory failureCategory,
        RetryDisposition retryDisposition,
        ProviderDiagnostic diagnostic,
        SlackMessageReference messageReference,
        Instant completedAt,
        String safeSummary) {

    public boolean accepted() {
        return outcome == DeliveryOutcome.ACCEPTED;
    }
}

public record SlackMessageReference(
        String workspaceKey,
        String channelId,
        String messageTs) {
}
~~~

messageReference is populated only when the provider returns sufficient message-identifying data. For the Slack Web API, channel and ts can be stored. Incoming Webhooks typically confirm only with body ok, returning neither value.

safeSummary is a short, sanitized description for logs or operational UIs. It does not replace providerErrorCode.

## 4. Preserving provider codes while normalizing failure categories separately

A provider error code and an internal failure category serve different purposes:

| Provider code / signal | Internal category | Typical appropriate action |
|---|---|---|
| ratelimited or HTTP 429 | RATE_LIMITED | Wait per Retry-After, then bounded retry |
| invalid_auth | AUTHENTICATION | Check credential/installation; do not continuously retry old token |
| token_revoked | AUTHENTICATION | Move installation to re-authorization-required state |
| missing_scope | AUTHORIZATION | Add scope and re-authorize per workflow |
| not_in_channel | DESTINATION | Check bot membership and channel configuration |
| channel_not_found | DESTINATION | Check channel ID, workspace, and route |
| invalid_payload or schema error | INVALID_REQUEST | Fix payload before resending |
| HTTP 5xx | TRANSIENT_PROVIDER or UNKNOWN | Assess likelihood that request was already processed before retrying |
| Timeout after starting request transmission | TRANSPORT | Mark UNKNOWN and reconcile if operation can create messages |
| Unknown error code | UNKNOWN | Store verbatim code; do not guess action |

This table is a suggested application classification, not an exhaustive list of all Slack error codes. The provider may introduce new codes or return different errors by method and workspace. When encountering an unknown code, preserve the string verbatim and use a safe fallback rather than turning it into a supposedly known failure.

Do not erase the distinction between invalid_auth and token_revoked. Both fall under authentication, yet operations need the original code to tell whether credentials are wrong, expired, or revoked.

Similarly, not_in_channel and channel_not_found both prevent message delivery yet require different fixes. A generic internal DESTINATION category must never replace the original diagnostic details.

## 5. Handling Slack Web API responses

The Slack Web API normally returns JSON with an ok field. Therefore, inspecting only HTTP status is insufficient. The application must check ok and extract error if present.

Example:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

if (response.isOk()) {
    String actualChannel = response.getChannel();
    String messageTs = response.getTs();

    if (actualChannel == null || actualChannel.isBlank()
            || messageTs == null || messageTs.isBlank()) {
        return acceptedWithoutReferenceResult(eventId);
    }

    return acceptedResult(
            eventId,
            new SlackMessageReference(workspaceKey, actualChannel, messageTs));
}

String providerCode = response.getError();

return slackErrorMapper.fromApiError(
        eventId,
        "chat.postMessage",
        providerCode);
~~~

acceptedResult, acceptedWithoutReferenceResult, and slackErrorMapper are illustrative internal components. When ok=true, store channel and ts from the response, keeping ts as a string. If the response confirmed ok while missing reference fields, keep outcome ACCEPTED and record the missing-metadata anomaly; do not change it to UNKNOWN since Slack confirmed acceptance. Never fabricate timestamps or store only the input channel ID as proof Slack created a message.

If the response has ok=false, extract error verbatim and pass it to the mapper. For example, the mapper may classify missing_scope as AUTHORIZATION while retaining providerErrorCode="missing_scope" in the result.

HTTP 200 with ok=false is a Slack API-level business failure. Never turn it into success simply because HTTP transport returned 200.

### Handling Slack Java SDK exceptions

SDK calls may throw exceptions due to network, HTTP, or decoding errors. The adapter should use a dedicated mapper to extract accessible details from exceptions per the SDK version in use:

~~~java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(message));

    return mapSlackResponse(eventId, response);
} catch (IOException exception) {
    return transportFailureMapper.fromIoException(
            eventId,
            "chat.postMessage",
            exception);
} catch (SlackApiException exception) {
    return slackExceptionMapper.fromApiException(
            eventId,
            "chat.postMessage",
            exception);
}
~~~

The mapper must determine whether the request definitely was not sent, the provider returned an error response, or the outcome is undetermined. Not all IOExceptions are equal. A DNS failure before connecting indicates the request never reached Slack; a connection reset after sending the body can make the outcome UNKNOWN.

How HTTP status, headers, or response body are extracted from SlackApiException depends on the SDK version. Use the actual API of your project's dependency; do not parse exception.getMessage() strings to infer error codes if the SDK exposes structured responses.

## 6. Handling Incoming Webhook responses

Incoming Webhooks follow a different response protocol than Web API methods. On success, Slack typically returns HTTP 200 with plain-text body ok. The adapter must inspect status and confirmation body, then normalize the result.

~~~java
try {
    ResponseEntity<String> response = webClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(Map.of("text", message))
            .retrieve()
            .toEntity(String.class)
            .block(Duration.ofSeconds(5));

    if (response == null) {
        return unknownWebhookResult(eventId);
    }

    String body = response.getBody() == null
            ? ""
            : response.getBody().trim();

    if (response.getStatusCode().is2xxSuccessful()
            && "ok".equals(body)) {
        return acceptedWebhookResult(eventId);
    }

    return webhookErrorMapper.fromResponse(
            eventId,
            response.getStatusCode().value(),
            body,
            response.getHeaders());
} catch (WebClientResponseException exception) {
    return webhookErrorMapper.fromHttpException(eventId, exception);
} catch (WebClientRequestException exception) {
    return transportFailureMapper.fromWebClientException(
            eventId,
            exception);
}
~~~

This is a synchronous illustrative example; in reactive applications, compose Mono instead of calling block. webhookUri must come from a secret store and never appear in logs or exceptions.

Do not assume Incoming Webhook bodies share the Web API JSON structure. Some webhook errors return text such as invalid_payload, no_service, no_active_hooks, or action_prohibited. Preserve the received body/code after reasonable whitespace normalization; if the response contains unexpected content, store only the recognized code portion and a sanitized summary.

Webhooks do not return channel and ts the way chat.postMessage does. Therefore, do not create fake SlackMessageReference objects for webhook adapters.

## 7. Distinguishing retryable errors from errors requiring root-cause fixes

Do not retry every error under the same policy:

| Scenario | Outcome | Retry disposition | Reason |
|---|---|---|---|
| Slack returns ok=true with channel and ts | ACCEPTED | NEVER | Provider confirmed acceptance |
| HTTP 429 with Retry-After | REJECTED | AFTER_DELAY | Wait the exact duration Slack requires |
| missing_scope | REJECTED | NEVER | Proper permissions must be granted first |
| not_in_channel | REJECTED | NEVER | Membership/route must be fixed |
| invalid_payload | REJECTED | NEVER | Data or formatter must be fixed |
| Connection failed before request was sent | NOT_SENT | AFTER_DELAY | Safe to retry since provider did not receive request |
| Timeout after request may have reached Slack | UNKNOWN | RECONCILE_FIRST | Immediate retry can create duplicate message |
| Provider 5xx when completion is unclear | UNKNOWN | RECONCILE_FIRST | Method semantics must be evaluated |
| New unmapped error code | REJECTED or UNKNOWN depending on response | Default no auto-retry | Avoid guessing root cause |

HTTP 429 must follow the Retry-After header when present. Compute the retry time from the seconds returned by the provider, persist it to the queue or database, and do not send earlier. Positive jitter may be added to spread out workers, but must never schedule retries earlier than Retry-After.

For 5xx errors, consider the operation semantics. A read call may be safer to retry than a chat.postMessage call creating a new message. If it is unknown whether Slack executed the operation, use UNKNOWN and reconcile first.

## 8. Do not equate timeouts with confirmed failures

A timeout can occur at several stages:

- Before opening a connection to Slack.
- While transmitting the request body.
- After Slack received and processed the request but before the response reached the application.
- While the application reads the response.

Only when the application has proof the request was not transmitted to the provider can it mark NOT_SENT. If the request may have been sent, mark UNKNOWN.

For example: a worker calls chat.postMessage, Slack creates the message successfully, yet the connection resets before the worker reads the response. If the worker retries immediately, Slack may create a second message. Without channel and ts from the first response, the backend also lacks a direct identifier to update that message.

With state UNKNOWN, you can:

1. Record the transport cause and request start/end timestamps.
2. Retain the internal event ID and used destination.
3. If there is a correlation mechanism in message content, use it to aid reconciliation; never put sensitive data into messages.
4. Where permitted and necessary, read conversation data via the Web API within rate-limit policies to locate the corresponding message.
5. Move to an intervention-needed state if certainty cannot be established.
6. Only retry if business policy accepts duplicate risk or an appropriate deduplication mechanism exists.

Do not claim Slack provides an idempotency key for chat.postMessage if the API in use does not support one. An outbox keeps work durable, yet by itself does not create exactly-once delivery between the database and Slack.

## 9. Preserving provider codes across layers

Original error codes traverse multiple layers: Slack adapter, notification service, queue worker, database, and operational dashboards. If each layer rewrites the code into a different string, original information is lost.

A sound rule:

- providerErrorCode: preserve the exact error code received from the provider.
- failureCategory: normalized internal error category.
- safeSummary: short description for operators.
- retryDisposition: decision from the current policy.
- providerRequestId: provider-supplied correlation ID if present.
- eventId and attemptNo: links to internal event and attempt.

Example record:

~~~json
{
  "eventId": "evt_01JQ8N4M",
  "attemptNo": 2,
  "provider": "slack",
  "operation": "chat.postMessage",
  "outcome": "REJECTED",
  "failureCategory": "AUTHORIZATION",
  "retryDisposition": "NEVER",
  "providerErrorCode": "missing_scope",
  "httpStatus": 200,
  "providerRequestId": null,
  "safeSummary": "Slack app lacks a required permission",
  "observedAt": "2026-12-13T10:20:00Z"
}
~~~

This is an illustrative schema, not a raw Slack JSON response. The key point is that providerErrorCode remains missing_scope even while the application uses category AUTHORIZATION and a summary in another language.

Never replace the error code with a localized translation inside providerErrorCode. If translations are needed for display, use a separate summary field.

## 10. Storing individual attempts and overall state

Do not merely overwrite last_error on a single notification row. If the first attempt hits a rate limit and the next hits a token error, overwriting history prevents operations from understanding why the state changed.

Separate the overall delivery state table from the attempt history table:

~~~sql
CREATE TABLE notification_delivery (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id VARCHAR(100) NOT NULL,
    workspace_key VARCHAR(100) NOT NULL,
    destination_key VARCHAR(100) NOT NULL,
    delivery_status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    accepted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (event_id, workspace_key, destination_key)
);

CREATE TABLE notification_delivery_attempt (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    delivery_id BIGINT NOT NULL,
    attempt_no INTEGER NOT NULL,
    provider VARCHAR(40) NOT NULL,
    operation VARCHAR(80) NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    failure_category VARCHAR(40),
    retry_disposition VARCHAR(32),
    provider_error_code VARCHAR(160),
    http_status INTEGER,
    retry_after_header VARCHAR(40),
    provider_request_id VARCHAR(160),
    safe_diagnostic_json TEXT,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    UNIQUE (delivery_id, attempt_no)
);
~~~

Identity syntax and JSON column types should be adapted to your database engine. safe_diagnostic_json can be stored as JSON/JSONB if supported by the DBMS.

The delivery table holds the current state for fast worker queries. The attempt table records the history of every call, including original error codes and diagnostics. If the third attempt succeeds, the previous two remain available for retry analysis and config improvement.

When Slack confirms success, update accepted_at, set status SENT, and store channel/ts in an appropriate message reference table. If the database fails after Slack already confirmed, never turn the provider outcome into REJECTED; record a separate persistence/reconciliation incident for follow-up.

## 11. Building a centralized mapper without turning provider codes into enums

A mapper can classify Slack error codes:

~~~java
public class SlackErrorMapper {
    public DeliveryResult fromApiError(
            String eventId,
            String operation,
            String providerCode,
            Integer httpStatus,
            String retryAfter,
            Instant observedAt) {

        String code = providerCode == null ? "" : providerCode;

        DeliveryFailureCategory category;
        RetryDisposition retry;

        switch (code) {
            case "ratelimited" -> {
                category = DeliveryFailureCategory.RATE_LIMITED;
                retry = RetryDisposition.AFTER_DELAY;
            }
            case "invalid_auth", "token_revoked" -> {
                category = DeliveryFailureCategory.AUTHENTICATION;
                retry = RetryDisposition.NEVER;
            }
            case "missing_scope" -> {
                category = DeliveryFailureCategory.AUTHORIZATION;
                retry = RetryDisposition.NEVER;
            }
            case "channel_not_found", "not_in_channel" -> {
                category = DeliveryFailureCategory.DESTINATION;
                retry = RetryDisposition.NEVER;
            }
            case "invalid_payload", "invalid_blocks", "msg_too_long" -> {
                category = DeliveryFailureCategory.INVALID_REQUEST;
                retry = RetryDisposition.NEVER;
            }
            default -> {
                category = DeliveryFailureCategory.UNKNOWN;
                retry = RetryDisposition.NEVER;
            }
        }

        ProviderDiagnostic diagnostic = new ProviderDiagnostic(
                "slack",
                operation,
                providerCode,
                httpStatus,
                retryAfter,
                null,
                observedAt,
                Map.of());

        return new DeliveryResult(
                eventId,
                DeliveryOutcome.REJECTED,
                category,
                retry,
                diagnostic,
                null,
                observedAt,
                "Slack rejected the operation");
    }
}
~~~

The cases here are an illustrative mapping of common errors. Cross-reference the Slack API method and version in use, and add newly observed codes over time. providerCode is passed verbatim into ProviderDiagnostic rather than replaced by an enum.

In production, HTTP 429 should take precedence based on status/headers even when the body lacks a recognized error code. For Web API responses with ok=false at HTTP 200, use the JSON error code. For Incoming Webhooks, the parser must process plain-text bodies per the webhook contract rather than attempting Web API JSON parsing.

Never use Map.of() if null values are needed; the example above uses an empty map. When adding attributes, filter out nulls and strip sensitive data before constructing the record.

## 12. Separating transport errors from provider errors

Provider errors are responses sent back by Slack. Transport errors are issues along the network path or in the client. Keep these two separated:

| Error layer | Examples | Details to store |
|---|---|---|
| Provider response | missing_scope, channel_not_found | Provider code, HTTP status, API method |
| Rate limit | HTTP 429, Retry-After | Status, raw header, computed retry timestamp |
| DNS/connect | Hostname resolution failure or connection failure | Exception type, failure stage, duration |
| TLS | Invalid certificate or handshake failure | Exception type and configured hostname; never log secret URLs |
| Read timeout | Request sent but response not received in time | Outcome UNKNOWN if provider may have processed |
| Serialization | Failed to produce JSON before sending | NOT_SENT, formatter error type |
| Local validation | Missing channel ID or empty message | NOT_SENT, filtered failing field |

Do not invent a fake provider code like timeout in providerErrorCode if Slack did not return that code. Use failureCategory=TRANSPORT, providerErrorCode=null, and store the sanitized exception class/message in internal diagnostics.

This lets dashboards distinguish "Slack rejected the request" from "the application does not know whether the request reached Slack."

## 13. Safe diagnostics and avoiding secret leaks

Diagnostic data must be useful without containing credentials or sensitive content. Never log full Slack SDK or WebClient requests/responses directly in production if they might contain tokens, webhook URLs, payloads, or user data.

Store or log:

- Internal event ID and attempt number.
- Provider, transport, and API method.
- Internal workspace key and destination key.
- HTTP status and verbatim provider error code.
- Retry-After and computed retry time.
- Provider request ID if supplied in the response.
- Exception class and filtered, length-bounded message.
- Send time, response time, and duration.
- channel/ts where allowed by retention policy.

Never store or log:

- Bot tokens, refresh tokens, client secrets, or Signing Secrets.
- Incoming Webhook URLs and temporary upload URLs.
- Authorization headers, cookies, or session data.
- Full message bodies containing customer data or internal secrets.
- Unbounded raw response bodies or those potentially containing sensitive data.
- Signed URLs with credentials in query strings.

When storing provider codes, cap length, strip control characters, and prevent error strings from injecting newlines into logs. Keep the code intact after validation—do not automatically lowercase or translate it if exact lookup is desired.

If raw responses must be retained to investigate severe incidents, use an access-restricted, encrypted store with short retention and dedicated approval workflows. By default, persist only allowlisted structured diagnostic fields.

## 14. Using normalized results in Spring workers

Workers should not understand every detail of Slack responses. The adapter returns DeliveryResult; the worker uses outcome and retry disposition to update the outbox.

~~~java
public void process(NotificationJob job) {
    DeliveryResult result = sender.send(job.command());

    attemptRepository.save(
            DeliveryAttempt.from(job, result));

    switch (result.outcome()) {
        case ACCEPTED -> {
            deliveryRepository.markSent(
                    job.deliveryId(),
                    result.messageReference(),
                    result.completedAt());
        }
        case NOT_SENT, REJECTED -> {
            if (result.retryDisposition() == RetryDisposition.AFTER_DELAY) {
                scheduleRetry(job, result);
            } else {
                deliveryRepository.markFailed(job.deliveryId(), result);
            }
        }
        case UNKNOWN -> {
            deliveryRepository.markForReconciliation(
                    job.deliveryId(),
                    result);
        }
    }
}
~~~

This is an illustrative orchestration flow. If NOT_SENT represents a transient network error, policy may schedule a retry; if it is a validation error, do not retry. In real implementations, workers also inspect failureCategory, attempt count, deadlines, and specific retryAt timestamps before deciding.

For REJECTED due to HTTP 429, the adapter or mapper can return AFTER_DELAY with a retry timestamp computed from Retry-After. For config errors like missing_scope, return NEVER and preserve the raw code so operations can fix permissions. For UNKNOWN, do not transition directly to FAILED or RETRY; reconcile per policy.

Only one layer should own retries. If the Slack SDK, WebClient, and worker all retry independently, request counts multiply and attempt tracking breaks down. Configure the SDK in alignment with the application's retry owner.

## 15. Testing mappings and diagnostic preservation

Mappers are critical logic and deserve dedicated unit tests. The goal is not only accurate categorization, but ensuring original provider codes are never lost.

Test cases:

1. ok=true with channel and ts produces outcome ACCEPTED and preserves message reference.
2. ok=false with missing_scope produces category AUTHORIZATION, retry NEVER, and provider code remains missing_scope.
3. channel_not_found and not_in_channel preserve distinct raw codes despite sharing the destination category.
4. HTTP 429 stores status and Retry-After and does not retry before the provider-allowed timestamp.
5. Incoming Webhook body ok produces outcome ACCEPTED.
6. Incoming Webhook error body preserves the sanitized valid code without parsing as Web API JSON.
7. Unmapped new provider codes are preserved verbatim without auto-retrying.
8. DNS/connect failures are distinguished from read timeouts after requests may have been sent.
9. Timeout after chat.postMessage produces UNKNOWN and enters reconciliation.
10. Success response missing channel or ts does not fabricate a fake message reference.
11. Database failure after provider acceptance does not turn into a provider rejection.
12. Logs/diagnostics contain no bot tokens, webhook URLs, Authorization headers, or sensitive payloads.
13. Attempt history preserves earlier error codes after a subsequent retry succeeds.
14. Workers retry strictly once per policy without nested retries across layers.

Error-code preservation test example:

~~~java
@Test
void preservesOriginalSlackErrorCode() {
    SlackErrorMapper mapper = new SlackErrorMapper();

    DeliveryResult result = mapper.fromApiError(
            "evt-123",
            "chat.postMessage",
            "missing_scope",
            200,
            null,
            Instant.parse("2026-12-13T10:20:00Z"));

    assertEquals(DeliveryOutcome.REJECTED, result.outcome());
    assertEquals(
            DeliveryFailureCategory.AUTHORIZATION,
            result.failureCategory());
    assertEquals(
            "missing_scope",
            result.diagnostic().providerErrorCode());
    assertEquals(
            RetryDisposition.NEVER,
            result.retryDisposition());
}
~~~

Add tests for unknown error codes to ensure the mapper does not strip the original string or turn every error retryable. Use a fake Slack client or mock HTTP server to test responses; never inject fake failures into a production workspace.

## 16. Pre-production checklist

- [ ] Provider results are normalized into explicit outcomes.
- [ ] Outcomes are separated from internal notification processing states.
- [ ] Internal failure categories do not replace original provider error codes.
- [ ] Error codes are stored as strings with exact spelling preserved.
- [ ] Slack Web API checks ok, not solely HTTP status.
- [ ] Incoming Webhooks check both HTTP status and body ok.
- [ ] HTTP 429 persists Retry-After and schedules retries at the right time.
- [ ] Auth, scope, destination, and payload errors are not retried infinitely.
- [ ] Timeouts after sending can produce UNKNOWN and enter reconciliation.
- [ ] Success saves channel/ts from Slack when supplied in the response.
- [ ] Each attempt has a separate attempt record preserving failure history.
- [ ] Provider request ID and diagnostic fields are stored only when present and sanitized.
- [ ] No tokens, webhook URLs, Authorization headers, or sensitive raw payloads are logged.
- [ ] Unit tests cover mappings, retry disposition, and provider code preservation.
- [ ] Integration tests cover Web API, Incoming Webhooks, 429s, and timeouts.
- [ ] Dashboards distinguish provider errors, transport errors, and undetermined outcomes.

Result normalization lets workers and adapters handle Slack consistently, while preserving original error codes helps operations investigate actual root causes. By separating outcome, failure category, retry disposition, and provider diagnostics, Java/Spring applications can make controlled retry decisions, keep per-attempt history, and avoid treating timeouts as confirmed failures or HTTP 200 as Web API success.

## References

- [Slack Web API error handling](https://docs.slack.dev/apis/web-api/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Java SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)

# Revoked Webhooks, Archived Channels, and Payload Errors

An Incoming Webhook is a secret endpoint that a Java/Spring application uses to post notifications into a chosen Slack channel. The endpoint is linked to a Slack app and channel during setup. When a webhook is revoked, the target channel is archived, or the payload is invalid, requests can fail even though the application boots normally.

To handle failures reliably, distinguish three root-cause categories:

- **Invalid credential or webhook**: the URL was revoked, disabled, or misconfigured.
- **Unusable destination**: the channel was archived, deleted, or is no longer compatible with the webhook configuration.
- **Invalid or rate-limited request**: malformed JSON, invalid Block Kit structure, workspace policy rejection, or Slack rate limiting.

Do not handle every error by resending the exact same request. Configuration and payload errors must be fixed before further delivery; only transient errors are appropriate for controlled retries.

## 1. Lifecycle of an Incoming Webhook

An Incoming Webhook is typically created from the Slack API Dashboard under Incoming Webhooks. After enabling the feature, someone authorized to install apps clicks **Add New Webhook to Workspace**, picks a channel, and approves permissions. Slack issues a dedicated URL for that webhook.

A webhook URL can be treated as a bearer-style credential: any process or person holding the URL can post notifications through that endpoint under its granted permissions. Therefore, manage the URL as a secret:

- Store it in a secret manager or service environment variables.
- Never commit URLs to Git, public config files, or documentation guides.
- Never write full URLs into logs, exceptions, traces, or monitoring systems.
- Restrict which users and services have read access to the secret.
- When exposure is suspected, revoke the old webhook and generate a new URL.

A webhook is bound to the selected channel. Do not use a `channel` field in the payload to redirect a webhook to another channel. If the application needs dynamic routing to multiple channels, manage a separate webhook per channel or use the Web API with a bot token and channel ID.

The delivery flow looks like this:

~~~text
Java/Spring service
       |
       | HTTPS POST + JSON payload
       v
Incoming Webhook URL
       |
       v
Slack app installed in workspace
       |
       v
Channel linked to webhook
~~~

When an endpoint stops working, check the secret URL, app status, workspace, and target channel. A single HTTP error is not enough to conclude a webhook was revoked; verify against the configuration in the Slack API Dashboard.

## 2. When a Webhook Is Revoked or No Longer Valid

### 2.1. Common Causes

A webhook can stop working in the following situations:

- An administrator or app maintainer deleted or revoked the webhook.
- The app or integration permissions were removed from the workspace.
- Slack detected that the webhook URL was publicly exposed and revoked the credential to protect the workspace.
- The runtime environment secret was replaced with an old URL or a URL from another workspace.
- The URL value was truncated, padded with whitespace/newlines, or improperly escaped when injected into configuration.
- The channel bound to the webhook was deleted or no longer exists.

Slack may proactively revoke URLs detected as leaked. Do not keep attempting to use an old URL after receiving a revocation notice or confirming the webhook was deleted. Create a new webhook in the Dashboard, store the new URL in the secret manager, and update the service.

### 2.2. Recognizing Endpoint Errors

Incoming Webhooks typically respond with an HTTP status and plain-text content. Do not assume the body is always JSON. Common errors include:

| Response or Error | Possible Meaning | Recommended Action |
|---|---|---|
| HTTP 200, body **ok** | Slack accepted the request successfully | Record successful delivery |
| **no_service** | Webhook service or endpoint no longer exists | Check URL and webhook status in the Dashboard |
| **no_service_id** | Webhook identifier component in URL is invalid or no longer exists | Check injected secret and create a new webhook if deleted |
| **no_active_hooks** | No active webhooks remain for the corresponding endpoint/service | Check if the webhook was disabled or revoked |
| **no_team** | Associated workspace is no longer valid or cannot be found | Verify workspace and webhook URL |
| **no_user** | Associated user identity or configuration is no longer valid | Check app status, installer account, and webhook |
| **channel_not_found** | Target channel does not exist or is no longer available | Check the channel bound to the webhook |
| HTTP 403 or **action_prohibited** | Workspace or admin policy blocks the action | Check policies and app permissions with an administrator |

Exact error codes can vary depending on integration state and Slack's response. Record both the status code and sanitized response body, then cross-check against webhook status in the Dashboard. Do not classify every 404 error as a revoked webhook; the channel or workspace may also be the cause.

### 2.3. Webhook Recovery Procedure

Once you confirm the old webhook is no longer valid:

1. Open the Slack API Dashboard and select the right Slack app.
2. Open **Incoming Webhooks** and inspect the list of active webhooks.
3. If the old webhook was revoked or deleted, select **Add New Webhook to Workspace**.
4. Choose the exact workspace and target channel for notifications.
5. Approve permissions per workspace workflow.
6. Save the new URL into the secret manager under the right environment configuration name.
7. Restart or reload service configuration according to your deployment mechanism.
8. Send a test notification carrying a correlation ID to verify the new endpoint.

Never send the new URL in public chat or place it in unprotected tickets. If the old URL leaked, purge the old secret from accessible storage and config histories, and inspect logs to confirm the URL is no longer being emitted.

## 3. When a Channel Is Archived or Deleted

### 3.1. Distinguishing Archived vs. Deleted Channels

An archived channel may still appear in Slack history, yet it no longer accepts new messages like an active channel. A deleted channel is no longer a valid destination for notifications. In both cases, a webhook bound to that channel may fail to deliver.

Do not automatically switch to a similarly named channel. Another channel may have different members and data visibility scopes than the original channel. Changing a notification destination must be approved via business configuration.

| Channel Status | Impact | Handling |
|---|---|---|
| Active | Can receive notifications if webhook and app remain valid | Continue sending and monitor responses |
| Archived | Does not receive new notifications like an active channel | Verify channel is archived; ask authorized personnel to unarchive or select a replacement channel |
| Deleted | Old channel ID is no longer a valid destination | Create/select a new channel and configure a new webhook |
| Private, bot/app lacks required access | Requests may be rejected even though the channel still exists | Check membership, app permissions, and workspace policies |

### 3.2. Handling Archived Channels

When errors indicate the channel is archived or no longer accepts messages:

1. Inspect the target channel in Slack and confirm its archived status.
2. Cross-check the configured channel ID or webhook against the actual channel.
3. If the channel should remain in use, ask someone with permission to unarchive it per workspace policy.
4. If the channel has been replaced, confirm the new channel with the business owner.
5. Create a webhook bound to the new channel in the Dashboard.
6. Update the secret and routing configuration, then run a delivery test.

An Incoming Webhook is bound to the channel chosen at creation time. You cannot change the target channel merely by adding or editing a `channel` field in the JSON payload. When changing channels, create a new webhook for the new destination or switch to the Web API if the application requires dynamic routing.

### 3.3. Do Not Automatically Fall Back to Another Channel

Automatically routing alerts to another channel when the primary channel is archived can leak operational information or send content to unauthorized groups.

If business workflows require a backup channel, declare it explicitly in configuration and predetermine:

- Which events are allowed to fail over to the backup channel.
- Who has authority to approve the backup channel.
- What kinds of information may be sent to the backup destination.
- How destination failovers are logged for auditing and traceability.

If no fallback policy exists, mark the notification as undelivered and route the error to internal operational workflows. Never infer a replacement channel from names or IDs.

## 4. Validating Payloads Before Sending

### 4.1. Valid JSON Payloads

Incoming Webhooks accept HTTP POST requests with JSON payloads. Applications must send the right `Content-Type` and UTF-8 encoding:

~~~http
POST <INCOMING_WEBHOOK_URL>
Content-Type: application/json; charset=utf-8

{
  "text": "Dịch vụ support-api vừa triển khai thành công."
}
~~~

Common payload errors stem from:

- Invalid JSON syntax, missing braces, or trailing/missing commas.
- Improperly encoded values, especially when content contains quotes, newlines, or Unicode characters.
- Missing displayable content.
- Field data types not matching Slack's required structure.
- Block Kit containing invalid blocks or sub-elements.
- Adding a `channel` field expecting it to redirect the destination channel.
- Double-serializing the payload so Slack receives a JSON string rather than a JSON object.

Use a library JSON serializer instead of manual string concatenation. This ensures proper escaping and avoids errors when notifications contain usernames, log snippets, or Vietnamese text.

### 4.2. Using `text` and Block Kit Properly

A simple payload can use the **text** field:

~~~json
{
  "text": "[PRODUCTION] support-api không kết nối được database."
}
~~~

When clearer layout is needed, use **blocks**:

~~~json
{
  "text": "Cảnh báo production: support-api không kết nối được database.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Database connection failed"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* support-api\n*Environment:* production\n*Status:* connection timeout"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Incident: INC-2026-0142"
        }
      ]
    }
  ]
}
~~~

When using Block Kit, verify:

- Every block has a valid **type** field.
- Sub-structures match the block type.
- Text fields use the right type, such as **plain_text** or **mrkdwn**.
- Arbitrary objects are not passed where Slack expects a string or block array.
- Content in each section complies with Block Kit size and count limits.
- A top-level **text** field is present as fallback content for notifications and screen readers where appropriate.

Not all valid JSON is a valid Slack payload. A JSON parser checks syntax only; Slack also validates schema and per-block rules.

### 4.3. Sending to Threads

If replying in a thread is needed, add the parent message's timestamp via the **thread_ts** field:

~~~json
{
  "text": "Đã hoàn tất kiểm tra incident INC-2026-0142.",
  "thread_ts": "1730000000.000100"
}
~~~

The timestamp must come from an existing Slack message belonging to the exact channel linked to the webhook. Never use a self-generated timestamp or a timestamp from a message in another channel.

The Incoming Webhook still sends to the channel bound to the URL. **thread_ts** only identifies the thread within that channel; it does not route the notification to another channel.

### 4.4. Fields Not to Use to Change Identity or Channel

Some legacy examples online include fields like **channel**, **username**, or **icon_emoji**. With modern Incoming Webhooks, the channel and sender identity are determined by the app/webhook configuration. Do not design new payloads assuming you can arbitrarily override the channel or identity through these fields.

If the sender identity must vary by business workflow, design separate apps or bot users accordingly. If you need per-request channel selection, use the Web API with a bot token and channel ID while checking membership and scopes.

## 5. Classifying Responses and Retry Decisions

Incoming Webhooks return an HTTP status and response content. Applications must store the delivery outcome per notification to decide the next action.

| Response Group | Examples | Action |
|---|---|---|
| Success | HTTP 200, body **ok** | Mark `SENT` and persist send timestamp |
| Invalid payload | HTTP 400, **invalid_payload**, **no_text** | Mark data error; fix payload before resending |
| Invalid credential/endpoint | HTTP 404, **no_service**, **no_service_id** | Inspect webhook; create a new URL if revoked |
| Policy rejection | HTTP 403, **action_prohibited** | Check workspace policy or integration permissions |
| Channel unavailable | **channel_not_found** or channel-state errors | Inspect channel and webhook configuration |
| Rate limit | HTTP 429 or **rate_limited** | Read `Retry-After` and retry after the specified wait |
| Service-side error | HTTP 5xx | Bounded retry with exponential backoff and jitter |
| Network error or timeout | No conclusive response received | Record unknown status and evaluate duplicate risk |

Do not infinitely retry 4xx errors. Resending a malformed payload, revoked webhook, or archived channel request will continue failing and pollute logs.

### 5.1. Handling Rate Limits

When Slack returns HTTP 429, inspect the **Retry-After** header and resend only after the time Slack permits. Do not use tight loops or immediate retries.

If a service sends many notifications, place them in a queue and throttle rates per webhook/channel. You can coalesce notifications of the same type or reduce repeated alert frequency to avoid overwhelming recipients.

### 5.2. Retrying Transient Errors

For 5xx errors or connection failures classified as transient, use exponential backoff with jitter and cap the number of attempts. Example:

~~~text
Initial send: send immediately
Retry 1: wait ~1 second + jitter
Retry 2: wait ~2 seconds + jitter
Retry 3: wait ~4 seconds + jitter
Limit reached: transition to FAILED and emit operational alert
~~~

These wait intervals are illustrative internal policy defaults; whenever Slack supplies `Retry-After`, prioritize that duration. Set an overall processing timeout so queues are not tied up indefinitely.

### 5.3. Preventing Duplicates on Timeout

A timeout does not prove Slack never received the notification. Slack may have processed the request while the response was lost in transit. If the application resends immediately, recipients may receive two identical messages.

Incoming Webhooks provide no idempotency key mechanism to guarantee one event produces one message. Therefore:

- Assign an event ID or correlation ID to each notification internally.
- Persist delivery states such as `PENDING`, `SENT`, `FAILED`, or `UNKNOWN`.
- When a timeout occurs after a request may have been transmitted, mark `UNKNOWN` and handle per reconciliation policy.
- Auto-retry only when you know the request was not delivered or the response confirms a retryable error.
- If alert content permits, include the incident ID or event ID in the message so operators can recognize duplicates.

Do not mark `SENT` simply because the HTTP client wrote the request to a socket. Mark success only after receiving a success response from Slack.

## 6. Implementing Response Handling in Java/Spring

The example below uses Spring `WebClient` to post JSON and retain status/body for error classification. The webhook URL is injected from secret configuration:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class SlackWebhookClient {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookClient(WebClient.Builder builder, String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public Mono<Void> send(Object payload) {
        return webClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .exchangeToMono(response ->
                response.bodyToMono(String.class)
                    .defaultIfEmpty("")
                    .flatMap(body -> {
                        if (response.statusCode().is2xxSuccessful()
                                && "ok".equalsIgnoreCase(body.trim())) {
                            return Mono.empty();
                        }

                        return Mono.error(new SlackWebhookException(
                            response.statusCode().value(),
                            body
                        ));
                    })
            );
    }
}
~~~

A custom exception can retain the status and sanitized response body:

~~~java
public class SlackWebhookException extends RuntimeException {
    private final int statusCode;
    private final String responseBody;

    public SlackWebhookException(int statusCode, String responseBody) {
        super("Slack Incoming Webhook failed with HTTP " + statusCode);
        this.statusCode = statusCode;
        this.responseBody = responseBody;
    }

    public int getStatusCode() {
        return statusCode;
    }

    public String getResponseBody() {
        return responseBody;
    }
}
~~~

This snippet illustrates response collection, not a complete retry policy. In a production implementation:

- Never log the **webhookUrl** value or include the URL in exception messages.
- Bound the length of response bodies written to logs and strip unnecessary data.
- Never allow unvalidated response bodies carrying sensitive data to enter public logs.
- Classify 400/403/404 to fix configuration or payloads without automatic retries.
- For 429, extract `Retry-After` from response headers and schedule a delayed resend.
- For 5xx, use bounded backoff.
- For unknown network errors, consider an `UNKNOWN` status to prevent duplicates.

In Spring applications, place notification delivery behind a queue or outbox if notifications are tied to important business transactions. This decouples transaction processing from Slack response times and enables tracking delivery state.

## 7. Ordered Diagnostic Checklist

When notifications fail to arrive in a channel, inspect in order to narrow down the root cause:

1. **Check URL configuration**: does the secret exist, match the environment, and have no truncation or extra whitespace?
2. **Check webhook in the Dashboard**: is the URL still listed among active webhooks for the right app and workspace?
3. **Check the channel**: does the channel still exist, is it active, and is it the channel chosen when creating the webhook?
4. **Check HTTP response**: are the status code and body **invalid_payload**, **no_service**, **channel_not_found**, **action_prohibited**, **rate_limited**, or another error?
5. **Check JSON**: was the payload serialized once, with the right `Content-Type` and displayable content?
6. **Check Block Kit**: does every block have valid schema, proper text field types, and content within limits?
7. **Check thread**: does the parent message timestamp exist and belong to the webhook's channel?
8. **Check retries**: does the system honor `Retry-After`, cap attempts, and avoid duplicates after timeouts?
9. **Check logs**: are correlation IDs and sanitized responses sufficient for tracing without exposing the webhook URL?

Quick decision table:

| Symptom | First Action to Take |
|---|---|
| **no_service** or **no_service_id** | Verify webhook URL and revocation status |
| **channel_not_found** | Check if channel was deleted, archived, or webhook points to the wrong destination |
| **invalid_payload** or **no_text** | Inspect JSON, `text`, and Block Kit |
| HTTP 403 | Check workspace policies and app permissions |
| HTTP 429 | Honor `Retry-After` and throttle the queue |
| HTTP 5xx | Bounded retry with backoff |
| Timeout with no response | Record `UNKNOWN` and avoid blind retries |

## 8. Testing Failure Scenarios

Use a test app and test channel to verify application behavior. Never intentionally expose a production webhook or revoke a credential serving live alerts.

| Test Scenario | Safe Simulation Method | Expected Outcome |
|---|---|---|
| Malformed JSON payload | Send a test payload missing braces or using invalid field types | Record payload error, no infinite retries |
| Invalid Block Kit schema | Send a test block missing a required field | Log Slack's response and fix payload only |
| Stale webhook | Use a test URL that has been deleted or revoked | Detect endpoint error, do not loop sends |
| Archived channel | Use a test channel archived by an administrator | Identify inactive destination and require reconfiguration |
| Rate limit | Generate controlled test load per workspace policy | Read `Retry-After` and delay requests |
| Simulated HTTP 5xx or network error | Use a mock server in integration tests | Bounded backoff and appropriate status recording |
| Post-send timeout | Simulate lost response after server accepts request | Mark `UNKNOWN` and assess duplicate risk |
| Payload with Vietnamese and special chars | Send test notification with diacritics, quotes, and newlines | JSON encodes accurately and renders intact |

Also test the happy paths: valid webhook accepting a text payload, webhook accepting Block Kit, and webhook posting a reply into a valid thread. After each test, confirm the message appears in the expected channel and no secret URLs appear in logs.

## 9. Operational Principles

Incoming Webhooks fit one-way notifications to configured channels. When a webhook is revoked, issue a new URL and update the secret; when a channel is archived or deleted, confirm a replacement destination before changing configuration. When payloads fail, fix data and schema before resending. When Slack rate-limits or experiences transient errors, use bounded retries and honor `Retry-After`.

For critical alerts, track per-attempt status, correlation ID, HTTP response, and next retry timestamp. This helps distinguish sent, rejected, and indeterminate notifications while reducing duplicate deliveries and channel noise.

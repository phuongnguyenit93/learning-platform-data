# invalid_payload, no_service, channel_is_archived, and Incoming Webhook errors

Slack Incoming Webhooks usually return HTTP **200** with a plain-text body **ok** when a message is posted successfully. On failure, the response may contain a short code such as **invalid_payload**, **no_service**, or **channel_is_archived**. A Java/Spring application must read both the HTTP status and the body, classify the error by root cause, and decide whether to fix the payload, replace the webhook, change the channel, or retry.

The key point is that these errors are not of the same kind. **invalid_payload** usually stems from the request the application constructed; **no_service** indicates the webhook is no longer usable; **channel_is_archived** indicates the destination channel cannot accept new messages. Retrying the exact same request cannot fix malformed JSON, a revoked webhook, or an archived channel.

## 1. How do Incoming Webhooks return results?

The application sends an HTTP **POST** to the webhook URL with **Content-Type: application/json** and a message payload. On success, Slack usually returns HTTP **200** and a plain-text body **ok**. On failure, Slack returns an appropriate status along with a plain-text body containing the error code.

Unlike many Web API methods that return JSON with **ok** and **error** fields, Incoming Webhook responses are usually not JSON. Do not try to parse an **invalid_payload** body as JSON or check only the HTTP status while ignoring the body.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

Example error response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: text/plain

invalid_payload
~~~

With the Java Slack SDK, **WebhookResponse** provides the status code, status message, and body. Calling **Slack.send(...)** can throw **IOException** on connection failures; errors where Slack rejects the request are normally represented in **WebhookResponse**. Therefore, distinguish transport failures from error responses received from Slack.

## 2. Distinguishing the three core errors

| Error code | Meaning | Handling approach |
|---|---|---|
| **invalid_payload** | The payload is malformed or its content cannot be parsed by Slack | Fix JSON, content type, escaping, or Block Kit and resend |
| **no_service** | The webhook has been disabled, deleted, or the URL/service is no longer valid | Check the installation and create/issue a new webhook |
| **channel_is_archived** | The channel bound to the webhook was archived and no longer accepts new messages | Unarchive the channel if permitted, or pick an active channel and create a corresponding webhook |

Slack currently documents these meanings in the Incoming Webhooks documentation. The webhook error changelog specifies **invalid_payload** as HTTP **400** and **channel_is_archived** as HTTP **410 Gone**. For **no_service**, current documentation describes the cause without guaranteeing a single status code in the error list; record both the actual status and body returned by the endpoint. [Incoming Webhooks error handling docs](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) · [Webhook HTTP status changelog](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/).

Do not use the status code alone to decide actions. The body indicates the exact error type, while the status helps group request errors, access failures, and service-side errors. If the status/body falls outside known groups, preserve the sanitized code for investigation and apply a safe default error policy.

## 3. invalid_payload: the request cannot be parsed

**invalid_payload** usually means the data sent to the webhook does not match the format Slack expects. Possible causes include:

- Invalid JSON, missing braces, or missing commas.
- Strings containing unescaped double quotes or newline characters.
- Body does not match **Content-Type**.
- Application sends form data while the endpoint expects JSON.
- Payload was assembled manually via string concatenation, breaking structure.
- Part of the content was serialized incorrectly or double-encoded.

Example invalid JSON:

~~~json
{
  "text": "Payment "txn-204" failed"
}
~~~

The quotes around **txn-204** terminate the JSON string prematurely. Valid payload:

~~~json
{
  "text": "Payment \"txn-204\" failed"
}
~~~

In Java, avoid assembling JSON by string concatenation. Use the Slack SDK payload object or a configured JSON serializer:

~~~java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;

Slack slack = Slack.getInstance();

Payload payload = Payload.builder()
    .text("Payment txn-204 failed")
    .build();

WebhookResponse response = slack.send(webhookUrl, payload);
~~~

This example uses **Payload** so the SDK serializes the content. If building payloads with a custom DTO, use Jackson's **ObjectMapper** to serialize rather than manually escaping quotes.

### Inspecting payloads before sending

When encountering **invalid_payload**, check in order:

1. Confirm the request uses HTTP **POST**.
2. Confirm **Content-Type** is **application/json**.
3. Capture the payload with sensitive data stripped to reproduce the error.
4. Parse the JSON with the application's serializer/parser before sending.
5. Check **text**, **blocks**, **attachments**, and nested objects.
6. Check special characters, Unicode, newlines, and dynamic data.
7. If using Block Kit, verify schema and limits for each block.

Validly parsed JSON can still violate Slack's schema. For example, **blocks** may be a valid JSON array, yet a section block might be missing its required text field. In that case, test the payload using Block Kit Builder or validate against Slack's required structure.

### Do not retry the exact same payload

**invalid_payload** is a request error. Resending the exact same bytes will continue failing and create useless requests. Mark the failure as permanent for the current payload version, save the error code, fix the renderer or input data, and then create a new attempt.

Do not randomly strip fields just to make a payload "go through." Doing so can omit critical details or alter business meaning. If a fallback is needed, build a tested fallback template—for example, short text containing only service, severity, event ID, and a lookup link.

## 4. no_service: webhook is no longer available

**no_service** indicates the Incoming Webhook being used has been disabled, deleted, or is no longer valid. This can occur when:

- An administrator or app manager deleted the webhook from workspace settings.
- The associated app or installation was uninstalled or modified.
- The URL was mistyped, truncated, or an outdated URL was used.
- The webhook was revoked after its secret was leaked.

A webhook URL is a secret granting permission to post messages to the linked destination. Never put URLs in logs, public tickets, source control, or Slack messages. Slack actively scans for and revokes leaked webhook URLs.

### How to recover

1. Identify the workspace and destination key of the failing job.
2. Check whether the webhook still exists in the app configuration of the right workspace.
3. Verify the URL comes from a secret manager or verified installation config, not a stale config file value.
4. If the webhook was deleted or revoked, create a new webhook via the Slack app installation/authorization workflow.
5. Update the corresponding secret in the secret manager.
6. Run a safe test message to a sandbox channel.
7. Only redrive failed jobs after the new webhook is verified.

Do not attempt to "fix" a webhook URL by guessing or swapping URL segments. The new URL must be issued by Slack. Also do not keep retrying the same old URL with exponential backoff: if the service was deleted, waiting longer will not bring it back.

### Managing webhooks per workspace and channel

An Incoming Webhook is created for an app installation and bound to a single channel chosen during installation. A specific webhook is not a shared URL for arbitrary channels. Store routing metadata alongside the secret reference:

| Metadata | Example | Notes |
|---|---|---|
| **workspace_id** | T01234567 | Identifies the workspace |
| **destination_key** | payment-alerts | Allowlisted internal key |
| **channel_id** | C01234567 | Channel chosen when issuing the webhook |
| **webhook_secret_ref** | secret/slack/payment-alerts | Secret reference; never store the raw URL |
| **installation_version** | v3 | Supports configuration rotation |

When receiving **no_service**, mark only the affected destination/installation as needing repair. Do not disable the entire Slack sender if other webhooks continue working.

## 5. channel_is_archived: channel does not accept new messages

**channel_is_archived** means the channel bound to the webhook has been archived. Archived channels do not accept new messages, including messages from Incoming Webhooks. This is a state of the receiving destination, not a JSON error or connection error.

Slack's changelog documents this code with HTTP **410 Gone**. Store both the response body and status code to distinguish it from **channel_not_found**, **no_service**, or **no_active_hooks**. Current documentation also lists **no_active_hooks** when an Incoming Webhook has been disabled. [Slack Source](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/) · [Current error list](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

### Restoring the destination channel

There are two approaches:

- **Unarchive the channel:** if the channel is still needed and an admin has permission to restore it, unarchive it and then verify the webhook with a test message.
- **Switch to an active channel:** create/issue a webhook for the new destination channel, update the destination mapping, and verify recipients.

Do not swap webhook URLs arbitrarily or merely change **channel_id** in the payload to switch channels. Incoming Webhooks inherit the channel selected in configuration; Slack's documentation also states webhooks cannot override the default channel via payload. If you need dynamic per-message channel selection, consider the **chat.postMessage** Web API with appropriate tokens and scopes.

### Avoiding misrouting notifications to a fallback channel

Never automatically redirect all failed messages to a shared default channel. A payment alert, security alert, or support payload may only be permitted for a defined audience. When a destination is archived:

1. Mark the destination **BLOCKED** or **NEEDS_RECONFIGURATION**.
2. Hold jobs in a pending state or move them to dead-letter per policy.
3. Send operational alerts to a separately approved fallback channel.
4. Switch destinations only after the new configuration is confirmed by the business owner.

## 6. Related Incoming Webhook errors to recognize

Besides the three main codes, Slack documents other responses:

| Body | Meaning | Typical appropriate action |
|---|---|---|
| **no_text** | Payload is missing the **text** field | Add valid text; if using blocks, still supply fallback text |
| **invalid_token** | Token/secret is invalid, expired, or missing | Check credentials and re-issue per workflow |
| **no_active_hooks** | Incoming Webhook has been disabled | Check app configuration and create/issue a new webhook if needed |
| **no_service_id** | service_id is missing or invalid | Check configuration/issued URL |
| **no_team** | Workspace is missing or invalid | Verify installation and workspace |
| **channel_not_found** | Channel does not exist or is invalid | Check channel and destination config |
| **user_not_found** | Referenced user does not exist | Check user ID and mention content |
| **action_prohibited** | Administrator restricted posting via webhook | Stop retrying and consult an admin |
| **posting_to_general_channel_denied** | Webhook is not allowed to post to **#general** per workspace policy | Choose a valid destination or request admin permission |
| **team_disabled** | Workspace is no longer active | Stop sending for that workspace and handle installation |
| **too_many_attachments** | Webhook attachment limit exceeded | Reduce attachment count or split content by design |
| **rollup_error** | Unexpected server error | Retry with bounds and monitor Slack status |

These descriptions are based on Slack documentation; specific status codes may depend on error type and webhook state. Do not guess status codes from the body where Slack has not published an explicit mapping.

## 7. Classifying errors into permanent, retryable, and configuration-needed

The application should translate error codes into internal action categories instead of scattering ad-hoc string handling everywhere.

| Category | Examples | Policy |
|---|---|---|
| Permanent payload | **invalid_payload**, **no_text**, **too_many_attachments** | Do not retry the same payload; fix content or template |
| Destination/configuration | **no_service**, **no_active_hooks**, **no_service_id**, **no_team**, **channel_is_archived**, **channel_not_found** | Mark destination as needing repair; wait for configuration update |
| Permission/policy | **action_prohibited**, **posting_to_general_channel_denied** | Stop auto-retry; requires admin or workspace owner |
| Credential | **invalid_token** | Rotate or re-issue secret per workflow |
| Transient service | HTTP 5xx, **rollup_error**, network error, timeout | Bounded retry with backoff and jitter |
| Rate limit | HTTP 429 if returned by endpoint | Honor **Retry-After** before retrying |

Do not treat all HTTP 4xx responses with the same action. For example, **invalid_payload** requires fixing JSON, **no_service** requires a new webhook, and **channel_is_archived** requires addressing the channel. Error codes enable choosing the exact right action.

For timeouts, the outcome may be undetermined: Slack may have received the message while the client never received the response. Do not auto-retry indefinitely. Record attempt ID and **UNKNOWN** state; if the system must avoid duplicates, reconcile by event ID and channel before redriving.

## 8. Reading WebhookResponse in the Java Slack SDK

The Java Slack SDK returns **WebhookResponse** with HTTP code, message, and body. Example:

~~~java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;

import java.io.IOException;

public class SlackWebhookSender {
    private final Slack slack = Slack.getInstance();

    public void send(String webhookUrl, String text) throws IOException {
        Payload payload = Payload.builder()
            .text(text)
            .build();

        WebhookResponse response = slack.send(webhookUrl, payload);
        int status = response.getCode();
        String body = response.getBody();

        if (status == 200 && "ok".equalsIgnoreCase(body)) {
            return;
        }

        throw classify(status, body);
    }

    private RuntimeException classify(int status, String body) {
        String error = body == null ? "" : body.trim();
        return switch (error) {
            case "invalid_payload", "no_text", "too_many_attachments" ->
                new SlackPermanentPayloadException(status, error);
            case "no_service", "no_active_hooks", "no_service_id",
                 "no_team", "channel_is_archived", "channel_not_found" ->
                new SlackDestinationException(status, error);
            case "action_prohibited", "posting_to_general_channel_denied" ->
                new SlackPolicyException(status, error);
            case "invalid_token" ->
                new SlackCredentialException(status, error);
            case "rollup_error" ->
                new SlackTransientException(status, error);
            default -> new SlackWebhookException(status, error);
        };
    }
}
~~~

The exceptions in this example are internal application types. Depending on SDK version, check **WebhookResponse** getter names via your IDE or pinned Javadoc; Java Slack SDK documentation illustrates responses having **code**, **message**, and **body**. The **send** method can throw **IOException** on connection issues, so callers must also catch and classify transport errors.

Do not lump every non-**200** response into **IOException**. An **invalid_payload** response proves Slack replied and rejected the request; it requires a payload-fix workflow, not a connection-loss workflow.

## 9. Sending with Spring RestClient and reading error bodies

If the application uses Spring Framework 6.1+ directly with **RestClient**, retain the ability to read response bodies for both success and failure statuses. **exchange** lets you inspect both status and body without default error handlers throwing exceptions before the application classifies them:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class SpringSlackWebhookClient {
    private final RestClient client;

    public SpringSlackWebhookClient(RestClient.Builder builder) {
        this.client = builder.build();
    }

    public void send(String webhookUrl, String jsonPayload) {
        client.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(jsonPayload)
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();
                String body = new String(
                    response.getBody().readAllBytes(),
                    java.nio.charset.StandardCharsets.UTF_8
                ).trim();

                if (status == 200 && "ok".equalsIgnoreCase(body)) {
                    return null;
                }

                throw SlackWebhookErrors.toException(status, body);
            });
    }
}
~~~

**SlackWebhookErrors.toException** is an internal classifier similar to the previous example. In production, use **ObjectMapper** to serialize DTOs into JSON rather than accepting arbitrary JSON from callers. Never log **webhookUrl** or put it into exception messages; the URL contains a secret.

## 10. Bounded retries without exposing secrets

Retry policy should be based on error category:

- **invalid_payload:** stop immediately; fix the payload before creating a new attempt.
- **no_service** or **no_active_hooks:** stop for that destination; issue a new webhook and then redrive.
- **channel_is_archived:** stop for the destination; unarchive or confirm a replacement channel.
- **action_prohibited:** stop and escalate to an administrator.
- HTTP **429:** wait per **Retry-After** if provided by the response.
- HTTP **5xx**, **rollup_error**, timeout, or connection error: bounded retry with exponential backoff and jitter.

An illustrative retry schedule for transient errors might be 5 seconds, 15 seconds, 45 seconds, 2 minutes, up to a 10-minute cap. This is only an illustrative configuration; tune according to SLOs, alert volume, and workspace policies. Never retry **invalid_payload** with the same body, nor retry a deleted URL as if it were a network blip.

When a destination has a configuration failure, pause jobs for that destination instead of letting every job repeat the same error. Other destinations can continue sending if they use separate webhooks/credentials.

### Protecting webhook URLs

- Store URLs in a secret manager or the platform's secret management mechanism.
- Never commit URLs to Git, Docker images, application logs, or CI output.
- Never place URLs into exceptions, trace spans, metric labels, or error reports.
- Never send URLs to frontends or external clients.
- Restrict secret read permissions by service account and environment.
- Rotate the URL immediately upon suspected exposure; update config and revoke the old webhook.

Slack warns that webhook URLs contain secrets and may be proactively revoked by Slack if leaked. [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

## 11. Logging and delivery states

Error logs must be sufficient for investigation without exposing URLs or sensitive contents:

| Log field | Example |
|---|---|
| **event_id** | payment-failed-204 |
| **workspace_id** | T01234567 |
| **destination_key** | payment-alerts |
| **attempt** | 2 |
| **http_status** | 400 |
| **webhook_error** | invalid_payload |
| **failure_category** | PERMANENT_PAYLOAD |
| **next_action** | FIX_PAYLOAD |

Never log webhook URLs, tokens, full request bodies, or customer data. If a payload must be reproduced, use sanitized fixtures stored in a controlled development environment.

A job state model may include:

- **PENDING:** waiting to be sent.
- **SENDING:** worker is executing the request.
- **SENT:** Slack returned HTTP **200** and body **ok**.
- **RETRY_WAIT:** transient error, waiting until next attempt time.
- **NEEDS_CONFIGURATION:** webhook, channel, or permissions need fixing.
- **PERMANENT_FAILURE:** invalid payload or error unrecoverable by retry.
- **UNKNOWN:** timeout left delivery outcome undetermined.

Do not mark **SENT** merely because a request was submitted to an executor or did not throw an exception. For Incoming Webhooks, the success criterion is an explicit response confirming **200** with **ok**.

## 12. Incident handling procedure by error code

When a send job fails, the worker can follow this workflow:

1. Read HTTP status and plain-text body.
2. Normalize the body by trimming whitespace; do not parse as JSON.
3. Classify the error code.
4. Save error code, destination key, event ID, and attempt.
5. Apply action: fix payload, fix webhook, fix channel, ask admin, or retry.
6. Only redrive after the root cause is resolved.
7. Verify the retry response and update state.

Examples:

| Response | Diagnosis | Next step |
|---|---|---|
| **400 invalid_payload** | Malformed JSON/Block Kit | Fix serializer or template and test fixture |
| **no_service** | Webhook no longer valid | Issue new URL and update secret |
| **410 channel_is_archived** | Channel is archived | Unarchive or pick approved new channel |
| **403 action_prohibited** | Workspace blocks action | Ask admin to review policy |
| **200 ok** | Slack confirmed receipt | Mark **SENT** |

If Slack returns an unknown code, do not discard the response. Record the sanitized status and body, classify temporarily as an undetermined error, and avoid aggressive retries. Mappings can be added after consulting Slack documentation.

## 13. Testing webhook errors without using production secrets

Test the classifier with mocked responses rather than intentionally breaking production webhooks. Use a mock HTTP server or mock **WebhookResponse**:

1. **200** + **ok** is classified as success.
2. **400** + **invalid_payload** becomes a permanent payload error.
3. **no_service** requires new webhook configuration and stops continuous retries.
4. **channel_is_archived** blocks the current destination.
5. **no_text** is recognized separately from **invalid_payload**.
6. **action_prohibited** routes to policy handling.
7. HTTP **429** honors **Retry-After** when present.
8. HTTP **5xx** is retried with bounds.
9. **IOException** is classified as a transport error.
10. Bodies with leading/trailing whitespace are normalized before classification.
11. Empty bodies or unknown error codes do not cause workers to mark **SENT**.
12. Logs contain no webhook URLs or sensitive payloads.

For integration testing, use a dedicated webhook in a sandbox workspace and test channel. Do not commit sandbox URLs to source control; use pipeline test secrets and revoke them when no longer needed.

## 14. Checklist for handling invalid_payload, no_service, and channel_is_archived

- [ ] Read both HTTP status and plain-text body.
- [ ] Confirm success via HTTP **200** and body **ok**.
- [ ] **invalid_payload** is resolved by fixing the payload; do not retry the exact same request.
- [ ] JSON is serialized via a library, never manual string concatenation.
- [ ] Block Kit is validated for structure and limits before sending.
- [ ] **no_service** transitions the destination to needing a new webhook.
- [ ] Webhook URLs are stored in a secret manager and never appear in logs.
- [ ] **channel_is_archived** halts deliveries to the archived channel.
- [ ] Replacement channels must be approved and have a matching webhook.
- [ ] Permission errors are escalated to admins without infinite retries.
- [ ] HTTP **429**, **5xx**, and network errors have appropriate retry/backoff policies.
- [ ] Timeouts are recorded as undetermined outcomes when reconciliation is needed.
- [ ] Classifier tests cover both known and unknown error codes.

Incoming Webhooks have a simple response format that still provides enough information for the application to choose the right action. Read status alongside body, fix the payload on **invalid_payload**, re-issue the webhook on **no_service**, handle the destination on **channel_is_archived**, and only retry errors that can genuinely self-recover.

## Slack documentation

- [Sending messages using incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Changes to errors for incoming webhooks](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/)
- [Incoming webhooks in the Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)

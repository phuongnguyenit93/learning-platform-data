# Authorization Bearer Token and Sending JSON

## 1. How the Slack Web API Authenticates Requests

The Slack Web API uses HTTPS to receive requests from applications. With a bot token, the application sends the token in the HTTP `Authorization` header using the Bearer scheme:

```http
Authorization: Bearer xoxb-your-bot-token
```

The token represents the bot user of a Slack app installation in a workspace. Slack uses the token and granted OAuth scopes to determine which operations the request is permitted to perform. For sending messages via `chat.postMessage`, the bot typically needs the `chat:write` scope and access to the target conversation.

Do not place the token in the URL query string, JSON payload, channel name, or message text. The Authorization header is the designated place for credentials. Requests must use HTTPS to protect tokens and payloads in transit.

## 2. Endpoint and `chat.postMessage` Request Structure

To send a message using the Web API, the application calls the endpoint:

```text
POST https://slack.com/api/chat.postMessage
```

Requests are sent as JSON with the `Content-Type: application/json` header. A minimal payload includes `channel` and `text`:

```http
POST /api/chat.postMessage HTTP/1.1
Host: slack.com
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "[ALERT] billing-api is experiencing elevated errors"
}
```

In this example, `C012ABCDEF` is an illustrative channel ID. In a real application, retrieve the channel ID from approved routing configuration. Do not rely on channel names as stable identifiers because names can change.

Common fields:

| JSON Field | Role |
|---|---|
| `channel` | ID of the channel or conversation receiving the message |
| `text` | Main text content or fallback content for messages with blocks |
| `blocks` | List of Block Kit elements to present a structured message |
| `thread_ts` | `ts` of the parent message when sending a reply to a thread |
| `reply_broadcast` | When supported and set to `true`, also posts the reply to the main channel stream |
| `unfurl_links` | Controls whether Slack expands link previews |
| `unfurl_media` | Controls whether Slack expands media content previews |

Only send fields needed for the use case. When sending a reply, use the stored `thread_ts` of the root message; do not use the `ts` of the latest reply as the parent timestamp.

## 3. Bearer Token vs. Incoming Webhook URL

Bearer tokens and Incoming Webhook URLs are two different authentication mechanisms:

| Mechanism | How credentials are sent | Target destination |
|---|---|---|
| Slack Web API | `Authorization: Bearer <token>` header | Usually passes channel ID in the JSON request |
| Incoming Webhooks | Secret webhook URL issued by Slack | URL is bound to a configured channel |

With the Web API, the token is sent in the header and the application can invoke multiple API methods depending on granted scopes. With Incoming Webhooks, the application POSTs the payload to the webhook URL; that URL itself is the secret authorizing sends to the configured destination. Do not send a bot token to a webhook URL or treat a webhook URL as a bot token.

If the system only needs to send simple messages to a fixed channel, Incoming Webhooks may suffice. If flexible routing, threading, retrieving `ts` in the response, or additional API operations are needed, the Web API is usually a better fit.

## 4. Example Sending JSON with `curl`

You can test the endpoint with `curl` in a development environment. Store the token in the `SLACK_BOT_TOKEN` environment variable before running:

```bash
curl -X POST "https://slack.com/api/chat.postMessage" \
  -H "Authorization: Bearer ${SLACK_BOT_TOKEN}" \
  -H "Content-Type: application/json; charset=utf-8" \
  --data '{
    "channel": "C012ABCDEF",
    "text": "Test message from support notification service"
  }'
```

Do not replace the placeholder with a real token and commit the command into scripts, docs, or tickets. Some environments record command history; choose a secret-passing method appropriate for your environment and avoid printing environment variables to terminal logs.

A successful response typically has a JSON envelope with `ok: true`, `channel`, and `ts`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200",
  "message": {
    "type": "message",
    "text": "Test message from support notification service",
    "ts": "1733834700.000200"
  }
}
```

`ts` is the message identifier issued by Slack. Save this string verbatim alongside the channel ID if the application needs to update the message or continue the thread.

## 5. Building JSON Safely in Java/Spring

Do not construct JSON strings manually via string concatenation. Message content may contain quotes, newlines, backslashes, or Unicode characters; manual escaping easily produces invalid JSON or corrupts content. Use Jackson or an equivalent JSON library to serialize objects into JSON.

Example DTOs for request and response:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record SlackPostMessageRequest(
    String channel,
    String text,
    @JsonProperty("thread_ts") String threadTs
) {}

public record SlackPostMessageResponse(
    boolean ok,
    String channel,
    String ts,
    String error
) {}
```

The DTOs above are simplified models for this lesson. Actual responses may contain `message`, `warning`, `response_metadata`, or other fields. If additional data is needed, extend the DTO accordingly and handle optional fields safely.

### Sending with Spring `RestClient`

With Spring Framework 6.1 and later, `RestClient` provides a synchronous API for sending HTTP requests. Example:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class SlackWebApiClient {
    private final RestClient restClient;

    public SlackWebApiClient(String botToken) {
        this.restClient = RestClient.builder()
            .baseUrl("https://slack.com/api")
            .defaultHeader(
                "Authorization",
                "Bearer " + botToken
            )
            .defaultHeader(
                "Content-Type",
                MediaType.APPLICATION_JSON_VALUE
            )
            .build();
    }

    public SlackPostMessageResponse postMessage(
            SlackPostMessageRequest request) {
        SlackPostMessageResponse response = restClient.post()
            .uri("/chat.postMessage")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(SlackPostMessageResponse.class);

        if (response == null) {
            throw new IllegalStateException("Slack returned an empty response");
        }

        if (!response.ok()) {
            throw new IllegalStateException(
                "Slack API error: " + response.error()
            );
        }

        return response;
    }
}
```

Spring uses message converters and Jackson to serialize DTOs into JSON. The Authorization header is configured on the client; therefore, create clients with the token belonging to the correct installation and do not share a client holding a production token for staging tasks.

Call example:

```java
SlackPostMessageRequest request = new SlackPostMessageRequest(
    "C012ABCDEF",
    "[SEV-2] billing-api has elevated errors",
    null
);

SlackPostMessageResponse response = client.postMessage(request);
String rootTs = response.ts();
```

For a reply, pass `rootTs` in the `threadTs` field:

```java
SlackPostMessageRequest reply = new SlackPostMessageRequest(
    "C012ABCDEF",
    "Investigation is in progress.",
    rootTs
);
```

In production code, use dedicated exceptions for authentication errors, permission errors, channel errors, rate limits, and network errors instead of grouping everything into `IllegalStateException`. Retry handling should be based on error type and request state.

## 6. Sending JSON with Block Kit

When structured content is needed, the JSON request can include `blocks`. `text` remains useful as fallback content for notifications or clients that do not render full blocks. Simplified payload example:

```json
{
  "channel": "C012ABCDEF",
  "text": "[SEV-2] billing-api error rate increased",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API alert"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Environment*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Severity*\nSEV-2"
        }
      ]
    }
  ]
}
```

The illustrative payload must comply with Slack's Block Kit structure. Verify block limits, text lengths, and element types supported by the send method. Both `text` and each block's content must be sanitized; do not put tokens, personal data, or raw stack traces into JSON.

When using Java DTOs for blocks, you can create dedicated types or use the Slack Java SDK builders. This reduces structural mistakes compared to hand-crafting nested maps and gives better IDE type support.

## 7. Reading and Interpreting API Responses

Do not check HTTP status alone. The Slack API typically returns a JSON envelope with an `ok` field. A request can receive HTTP 200 yet have `ok` set to `false`, for instance when the token lacks permissions or the channel is invalid.

Example API-level error:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

The application must check all of the following:

1. HTTP transport-layer errors, such as timeouts, TLS errors, or HTTP 5xx.
2. HTTP status and response headers, especially `Retry-After` when Slack returns HTTP 429.
3. The `ok` field in the JSON body.
4. The `error` field and related metadata if `ok` is `false`.
5. `channel` and `ts` if the send operation succeeded.

Do not assume responses always contain `error`, `channel`, or `ts`. Only read `channel` and `ts` after confirming `ok: true`; handle optional fields safely.

## 8. Common Authentication and Permission Errors

| Error code | Common meaning | Handling guidance |
|---|---|---|
| `invalid_auth` | Invalid or rejected token | Check secret, installation, and workspace; verify whether the token has been revoked |
| `token_revoked` | Token has been revoked | Update installation or secret via OAuth flow; do not keep retrying with the old token |
| `missing_scope` | Token lacks required scope | Check API and scopes; request admin re-approval if needed |
| `not_in_channel` | Bot has not joined the channel or lacks required access | Invite the bot to the channel or adjust access permissions accordingly |
| `channel_not_found` | Channel ID does not exist within token scope or is inaccessible | Check workspace, channel ID, and routing configuration |
| `is_archived` | Channel has been archived | Disable the route or switch to an approved destination |
| HTTP 429 | Request is rate-limited | Honor `Retry-After` and throttle traffic |

Do not log tokens or the full Authorization header when handling errors. You may log error codes, HTTP statuses, request correlation IDs, and channel IDs in accordance with organizational logging policies.

## 9. Retries and Timeout Handling

If Slack returns HTTP 429, read `Retry-After` and wait at least the requested duration before retrying. Do not use a fixed delay shorter than the value Slack returned. For transient errors such as certain HTTP 5xx responses or network errors, retry with exponential backoff, jitter, and a maximum attempt limit.

Timeouts present a subtle problem: the application may fail to receive a response even though Slack already processed the request and created the message. Resending immediately may produce two identical messages in the channel. Therefore:

- Attach an internal `event_id` or `incident_id` to each event.
- Persist attempt status, send timestamp, and known outcome.
- Do not create a new root message solely because of a client timeout without evaluating whether the previous request might have succeeded.
- If Slack returns success, store `channel` and `ts` to continue the thread.
- Route uncertain-outcome cases to a reconciliation or bounded-handling workflow.

The Slack Web API should not be assumed to support an arbitrary idempotency key for `chat.postMessage`. Duplicate prevention must be designed at the application and queue layer, not just by adding a custom field to the JSON and expecting Slack to deduplicate.

## 10. Protecting Bearer Tokens in Java/Spring

A bot token grants permission to perform actions on the bot's behalf according to its granted scopes. If the token is exposed, others can exercise those permissions. Apply these principles:

- Store tokens in a secret manager or the deployment platform's secret store.
- Load tokens from runtime configuration; do not hard-code them in source code or Docker images.
- Do not commit `.env` files containing tokens to Git.
- Do not write Authorization headers, tokens, or webhook URLs to logs, exceptions, tracing attributes, or metric labels.
- Do not send tokens to browsers, mobile clients, or frontends.
- Use separate tokens for staging and production; restrict which users and service accounts can read secrets.
- Rotate or revoke tokens immediately if leakage is suspected and update the installation per Slack's workflow.
- Use HTTPS and verify the HTTP client's TLS configuration.

Example Spring configuration:

```yaml
slack:
  api:
    base-url: https://slack.com/api
    bot-token: ${SLACK_BOT_TOKEN}
```

The configuration file above only references an environment variable; the actual token value is supplied by the deployment environment or secret manager. Avoid enabling request/response body logging in production if payloads may contain sensitive information.

## 11. Testing Requests and Responses

You can test the Web API layer without calling live Slack by mocking the HTTP server or mocking `RestClient` at an appropriate boundary. Important cases include:

1. Request uses the correct endpoint, POST method, and `Content-Type: application/json`.
2. Header has the form `Authorization: Bearer ...`; the token does not appear in the body or URL.
3. JSON properly serializes Unicode characters, quotes, and newlines in messages.
4. Response `ok: true` returns `channel` and `ts` and stores them intact.
5. HTTP 200 with `ok: false` is handled as an API error.
6. HTTP 429 reads `Retry-After` and does not retry earlier than allowed.
7. HTTP 5xx and timeouts obey a bounded retry policy.
8. Responses missing optional fields do not cause unexpected null errors.
9. Logs do not contain tokens or sensitive payloads.

In integration tests against a real workspace, use a test app and test channel, a least-privilege token, messages without sensitive data, and verify the result in Slack. Do not run tests with production tokens or real alert channels unless authorized by process.

## 12. Complete Send Flow Example

Suppose `support-api` detects that a request processing job has failed. The notification service creates an event containing `event_id`, severity, service, and environment. The router selects the channel ID from configuration. The Slack adapter creates a DTO, serializes it to JSON, and calls `chat.postMessage` with a Bearer token.

If the response has `ok: true`, the application stores `channel` and `ts` alongside `event_id`. When an update arrives, the application sends a new request with `thread_ts` set to the root message's `ts`. If the response is `missing_scope`, the team inspects OAuth scopes; if it is 429, the adapter honors `Retry-After`; if it times out, attempt state is preserved to avoid duplicating the root message.

```mermaid
flowchart TD
    A[Application event] --> B[Notification service]
    B --> C[Select channel ID]
    C --> D[Create DTO and serialize JSON]
    D --> E[POST chat.postMessage]
    E --> F[Authorization Bearer token]
    E --> G[Slack API]
    G --> H{ok?}
    H -->|Yes| I[Save channel and ts]
    H -->|No| J[Classify API error]
    J --> K[Bounded retry or fix config]
```

During implementation, separate the message builder, authentication layer, HTTP client, and response handler for testability. Request JSON should be serialized by a library, Bearer tokens must be protected in headers, and every response must be checked for both HTTP status and Slack's `ok` field.

## 13. Common Mistakes

- **Putting the token in the query string:** easily leaked through access logs, proxy logs, or URL history; use the Authorization header.
- **Sending the token in the JSON body:** incorrect authentication placement for the Slack Web API; keep the token in the Bearer header.
- **Forgetting `Content-Type: application/json`:** Slack cannot interpret the body in the expected format; set the exact content type.
- **Manually concatenating JSON strings:** prone to escaping bugs and Unicode corruption; serialize DTOs using Jackson or the SDK.
- **Checking HTTP 200 only:** Slack can return `ok: false` in the body; inspect the JSON envelope.
- **Treating an Incoming Webhook URL as a Bearer token:** they are two distinct authentication mechanisms with different calling patterns.
- **Logging the Authorization header:** exposes credentials; mask or strip sensitive headers.
- **Retrying immediately on timeout:** can create duplicate messages if Slack already processed the request; maintain attempt state and application-layer deduplication.
- **Ignoring `Retry-After`:** can result in continued rate limiting; respect the wait duration returned by Slack.
- **Not storing `ts` after a successful send:** makes continuing threads or updating messages difficult and can lead to unnecessary history reads.

With Java/Spring applications, send requests over HTTPS, place the bot token in `Authorization: Bearer`, serialize payloads using a JSON mapper, check both HTTP status and `ok`, and store `channel` and `ts` after a successful send. This is the foundation for building a secure, extensible Slack adapter supporting threads, Block Kit, retries, and recipient routing.

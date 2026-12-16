# `response_url`, Updating the Original Message, and Usage Limits

When a user clicks a button, selects a menu item, or performs an interaction in Slack, the application may receive an interaction payload containing `response_url`. This URL lets the application respond directly to the interaction context: post a new message, replace the content of the message that triggered the interaction, or delete that message. It is a capability URL issued by Slack for that interaction, not a general Slack Web API endpoint.

For Java/Spring applications, it is important to understand when to use `response_url`, when to use `chat.update`, and when to use `chat.postMessage`. `response_url` is suited for responding to the interaction-related message within a limited time window. `chat.update` is suited for messages managed by the application long-term when `channel` and `ts` are saved. `chat.postMessage` is suited for creating new messages or posting thread replies. Using the right mechanism updates the right message, avoids duplicate posts, and stays within Slack's usage limits.

```mermaid
flowchart TD
    A[User interacts with Slack message] --> B[Slack sends interaction payload]
    B --> C[Verify signature and timestamp]
    C --> D[Read response_url, channel, message, action]
    D --> E[HTTP ACK within 3 seconds]
    E --> F{Response goal}
    F -->|Reply to interaction / replace original message| G[POST response_url]
    F -->|Update long-lived app-managed message| H[chat.update]
    F -->|Create new message or thread reply| I[chat.postMessage]
    G --> J[Check HTTP result and response_url expiry]
    H --> K[Save revision and result]
    I --> K
```

## 1. What is `response_url`?

`response_url` is a URL Slack includes in some interaction payloads so the application can send responses tied to the interaction that just occurred. For example, a user clicks the "Claim" button on an incident card. Slack sends a payload to the app's Request URL; the payload may include `response_url`, `user`, `channel`, `message`, and action details. After verifying the payload, the backend can POST JSON to that URL to respond.

Common purposes:

- Replace the original message with a new status after the user clicks a button.
- Delete the original message when the operation is complete and deletion makes business sense.
- Send an ephemeral response visible only to the user who performed the interaction.
- Send an `in_channel` response visible to all channel members.
- Send the processing result after the backend has initially ACKed the interaction.

`response_url` is not a bot token and does not require an Authorization header like regular Slack Web API calls. The URL itself carries the capability to respond within the scope of that interaction. Therefore, treat this URL as a temporary secret: do not log it, put it in metrics, expose it to users, or accept arbitrary URLs from clients.

Not every Slack event type includes `response_url`. Only use it when the interaction payload actually contains this field. If it is absent, choose the appropriate Web API and identify the target message using verified fields.

## 2. Limits to keep in mind

`response_url` has a short lifespan and a capped number of responses. Per documented Slack behavior, a response URL can be used up to 5 times within 30 minutes of the interaction. Therefore, do not use it as an indefinite update mechanism for a long-lived message.

| Limit | Design implication |
|---|---|
| ~30-minute lifespan | Complete interaction responses within this window; afterward use the Web API if needed and authorized |
| Maximum 5 uses | Track the POST count per response URL; never use it for polling or continuous updates |
| Scoped to one interaction | Only respond to the context/message associated with the interaction that issued the URL |
| Capability URL | Protect like a secret; anyone holding the URL can exercise its response capability |
| Not a Web API replacement | Cannot be used to arbitrarily manage messages across channels or workspaces |

Each call to respond consumes from the usage budget. Do not assume retries after timeouts are free: if Slack received the request while the client lost the response, the next attempt may consume another slot and create a duplicate response. Persist the usage count and result of each attempt in the interaction state.

The 5-uses / 30-minute limit is specific to the response URL, not a shared quota for `chat.postMessage` or `chat.update`. Those Web API methods have their own rate limits per method/workspace/channel and must handle HTTP 429 using `Retry-After`.

## 3. Distinguishing `response_url`, `chat.update`, and `chat.postMessage`

These three mechanisms can produce similar visual output, but their scopes and lifecycles differ.

| Mechanism | Target affected | Authentication | When to use |
|---|---|---|---|
| POST `response_url` | Responds to the message/interaction that issued the URL | Verified interaction payload; URL is the capability | Immediate follow-up to button/action, replacing original message, or sending ephemeral/in-channel responses |
| `chat.update` | Message identified by `channel` and `ts` | Slack Web API token and message update permission | Updating app-managed messages beyond the response URL window |
| `chat.postMessage` | Creates a new message in a channel or thread | Slack Web API token and posting permission | New notifications, independent follow-ups, or replies with `thread_ts` |

Choose `response_url` when responding directly to a recent interaction still within its validity window. Choose `chat.update` when the application manages the state of a message whose reference was stored, including after 30 minutes. Choose `chat.postMessage` when you need a brand new message or a thread reply.

`response_url` is not a replacement for `chat.update` in all scenarios. It does not let the application specify an arbitrary `ts` to edit another message. Likewise, `chat.update` is not the way to send an ephemeral reply to the clicker if the target message is an ephemeral response not owned/managed by the bot.

## 4. Common fields in an interaction payload

An interaction payload may include the following fields, depending on interaction type:

| Field | Role |
|---|---|
| `type` | Interaction type, e.g., `block_actions` |
| `user` | User who performed the interaction |
| `team` | Workspace sending the interaction |
| `channel` | Channel containing the message if the interaction is channel-scoped |
| `message` | Content and metadata of the related message, when present |
| `actions` | Actions the user triggered |
| `response_url` | URL for sending responses within the interaction context |
| `trigger_id` | Short-lived ID used for certain actions such as opening a modal |
| `container` | Metadata about the associated container/view/message |

Do not assume every payload contains all fields. For instance, interactions inside a view/modal have a different structure from a button inside a channel message. The backend should deserialize by `type`, validate required fields for that payload type, and use `response_url` only when a valid value is present.

`response_url` is provided as a full URL. Never construct URLs manually from workspace ID, channel ID, or message timestamp. Never alter the path, query, or scheme of the URL issued by Slack.

## 5. Verifying the request before using `response_url`

Slack sends interactions to the Request URL configured in the Slack app. Before trusting the payload or using `response_url`, the backend must verify the request signature using the application's Signing Secret.

Standard verification flow:

1. Read the raw request body intact, prior to parsing form data or JSON.
2. Read the `X-Slack-Request-Timestamp` and `X-Slack-Signature` headers.
3. Construct the string `v0:{timestamp}:{rawBody}`.
4. Compute HMAC-SHA256 with the Signing Secret.
5. Compare the computed signature with the header using a constant-time comparison.
6. Reject requests with overly old timestamps, typically using a 5-minute window to mitigate replay risk.
7. Only after the signature is valid, parse the payload and store `response_url`.

Java verifier example:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;

public final class SlackSignatureVerifier {
    private final byte[] signingSecret;

    public SlackSignatureVerifier(String signingSecret) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
    }

    public boolean verify(String rawBody, String timestamp, String signature) {
        try {
            long requestEpoch = Long.parseLong(timestamp);
            long ageSeconds = Math.abs(Instant.now().getEpochSecond() - requestEpoch);
            if (ageSeconds > 300) {
                return false;
            }

            String baseString = "v0:" + timestamp + ":" + rawBody;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(baseString.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                signature.getBytes(StandardCharsets.UTF_8)
            );
        } catch (Exception invalidRequest) {
            return false;
        }
    }
}
```

This example uses `HexFormat`, which requires Java 17 or higher. On older Java versions, use an appropriate hex encoder. In production, check for null/blank headers, numeric-only timestamps, request size limits, and synchronized clocks. Never log the Signing Secret or raw bodies that may contain sensitive data.

If Slack sends the payload as `application/x-www-form-urlencoded` with a `payload` field, you must verify the signature against the entire raw form body before URL-decoding that field. Do not parse and re-serialize JSON to compute the signature because the body bytes will change.

## 6. ACKing the interaction within 3 seconds

Slack requires applications to respond to an interaction's HTTP request within about 3 seconds. This is an ACK confirming receipt of the interaction; it does not mean business work is complete or that a `response_url` reply has been sent.

Recommended flow for potentially long-running work:

1. Receive the request and verify the signature.
2. Parse the payload and validate the action and user permissions.
3. Persist the job to a queue/outbox along with the protected `response_url`.
4. Return a fast HTTP 200 to ACK the interaction.
5. A worker executes the business logic and POSTs the result to `response_url` while it is still valid.

Do not wait on a slow database query, call a payment system, or run an incident workflow before ACKing. If synchronous processing exceeds 3 seconds, Slack may show an interaction error even if the backend finishes later.

Structural controller example:

```java
@RestController
public class SlackInteractionController {
    private final SlackSignatureVerifier verifier;
    private final SlackInteractionQueue queue;

    @PostMapping(
        path = "/slack/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
        @RequestBody String rawBody,
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature
    ) {
        if (!verifier.verify(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        String payloadJson = SlackFormPayload.extractPayload(rawBody);
        SlackInteractionPayload payload = parsePayload(payloadJson);
        queue.enqueue(SlackInteractionJob.from(payload));

        return ResponseEntity.ok().build();
    }
}
```

`SlackFormPayload`, `SlackInteractionPayload`, `SlackInteractionQueue`, and `parsePayload` are internal abstractions to implement. The extractor must properly URL-decode the `payload` field after the signature has been verified. When enqueueing, store `response_url` as a temporary secret and never log it. If enqueueing fails, never return a success ACK and drop the interaction; use a transaction/outbox or return an appropriate error within Slack's timeout window.

## 7. Payload structure sent to `response_url`

The application POSTs JSON to `response_url`. Common fields include:

| Field | Meaning |
|---|---|
| `text` | Fallback text or new message text |
| `blocks` | Block Kit layout for the new or replacement message |
| `attachments` | Attachment content per supported Slack schemas |
| `response_type` | `ephemeral` or `in_channel` for a new response |
| `replace_original` | Replaces the original message associated with the interaction |
| `delete_original` | Deletes the original message associated with the interaction |

You do not need to send a bot token in an Authorization header when POSTing to a response URL. Use `Content-Type: application/json` and serialize the payload with a JSON library. Never concatenate JSON strings manually, as content may contain quotes, newlines, or Unicode characters.

Example sending a new ephemeral response:

```json
{
  "response_type": "ephemeral",
  "text": "You have claimed incident INC-2081."
}
```

An ephemeral response is visible only to the user who performed the interaction. If you want the entire channel to see the new response, use `response_type: "in_channel"`:

```json
{
  "response_type": "in_channel",
  "text": "payments-on-call has claimed incident INC-2081."
}
```

When `response_type` is omitted for a new response, the default behavior is ephemeral. Explicitly choose the response type to avoid accidentally making private button-clicker feedback public.

## 8. Replacing the original message with `replace_original`

When a button or action finishes and the original message should reflect the new state, send `replace_original: true` along with the new content. Slack replaces the original message linked to the response URL.

Example:

```json
{
  "replace_original": true,
  "text": "[ACKNOWLEDGED] Incident INC-2081 has been claimed by payments-on-call.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*:large_yellow_circle: ACKNOWLEDGED*\nIncident *INC-2081* has been claimed by `payments-on-call`."
      }
    }
  ]
}
```

The payload above replaces the entire original message. Send the complete text/blocks the message should display after updating; do not assume Slack merges new blocks with old ones. Keep a meaningful fallback `text` for notifications and accessibility.

`replace_original` only targets the original message attached to the response URL. It cannot be used by passing an arbitrary `channel` and `ts` to edit a different message. If you need to update another message, use `chat.update` with the right channel, timestamp, and an authorized token.

## 9. Deleting the original message with `delete_original`

If the interaction makes the original message obsolete, response URLs support `delete_original: true`.

```json
{
  "delete_original": true
}
```

Only delete when it is an intentionally designed behavior. For example, a temporary "Processing..." message can be deleted once complete if the outcome was delivered elsewhere. For incidents or alerts requiring audit trails, it is usually better to replace the message with a `RESOLVED` status rather than deleting it so readers retain visibility that the event occurred.

Do not send `replace_original` and `delete_original` in the same payload. Choose one action for the original message. If you want to both update the message and send extra information, issue separate responses within the 5-use budget or use the Web API per design.

## 10. Using `response_url` in Java/Spring

You can use `WebClient` to POST responses. `response_url` comes from the verified interaction payload; never accept a URL from arbitrary user-supplied parameters.

Client example:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class SlackResponseUrlClient {
    private final WebClient webClient;

    public SlackResponseUrlClient(WebClient.Builder builder) {
        this.webClient = builder.build();
    }

    public Mono<Void> post(String responseUrl, Map<String, Object> payload) {
        validateSlackResponseUrl(responseUrl);

        return webClient.post()
            .uri(responseUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .retrieve()
            .toBodilessEntity()
            .then();
    }

    private void validateSlackResponseUrl(String value) {
        URI uri = URI.create(value);
        if (!"https".equalsIgnoreCase(uri.getScheme())
            || !"hooks.slack.com".equalsIgnoreCase(uri.getHost())
            || uri.getUserInfo() != null) {
            throw new IllegalArgumentException("Invalid Slack response URL");
        }
    }
}
```

This example illustrates host allowlisting for standard Slack endpoints. If an organization's Slack deployment or workspace uses another officially documented host, update the allowlist in a controlled way. Never allow arbitrary URLs or internal hosts; validate HTTPS, hostname, and user-info to mitigate SSRF risks. Port checks and redirect policies can also be added. Never include `responseUrl` in exception messages or logs.

`retrieve()` treats HTTP 4xx/5xx as errors; catch errors in the worker and translate them into a delivery result with an appropriate status code. Do not block the event request thread calling this client if processing might exceed the ACK deadline. Use an asynchronous worker after durably persisting the interaction.

## 11. When should you switch to `chat.update`?

`response_url` only has a short usage window. If the application needs to update the message after that window expires, store `channel` and `ts` and use `chat.update` with an appropriate token.

Example:

```java
var response = methods.chatUpdate(request -> request
    .channel(reference.channelId())
    .ts(reference.messageTs())
    .text("[RESOLVED] Incident INC-2081 has been resolved.")
    .blocks(resolvedBlocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`chat.update` requires a Slack Web API token with the appropriate scope/permissions, plus the channel ID and message timestamp. Bots can generally only update messages posted by the bot itself; verify message ownership and actual Slack error responses. Never assume a bot can edit another user's message.

Save the reference right after creating a message via `chat.postMessage`: workspace key, channel ID, `ts`, business key, and message purpose. Do not use `response_url` as long-term storage or try to regenerate it after expiration.

## 12. When should you use `chat.postMessage` instead of response URL?

If the response needs to create a standalone message, post to a different channel, or add a reply to a stored thread, `chat.postMessage` is the better choice. A response URL is bound to the original interaction context and is not an arbitrary message routing API.

Example thread reply:

```java
var response = methods.chatPostMessage(request -> request
    .channel(reference.channelId())
    .threadTs(reference.rootMessageTs())
    .text("payments-on-call has completed verification.")
);
```

For a new message in another channel, use the resolved channel ID and verify the bot's permissions. Do not try passing `channel` or `thread_ts` into JSON sent to `response_url` to turn it into `chat.postMessage`.

## 13. Managing lifecycle and usage budget of a response URL

Because a response URL is limited to 5 uses in 30 minutes, each interaction job should have a lifecycle tracking record:

| Field | Meaning |
|---|---|
| `interaction_id` | Internal ID of the interaction |
| `action_id` | Action triggered by the user |
| `user_id` | User who performed the action |
| `workspace_key` | Source workspace |
| `channel_id` | Associated channel if any |
| `message_ts` | Original message timestamp if provided in payload |
| `response_url_secret_ref` | Reference to the encrypted URL in a secret store |
| `response_url_expires_at` | Expected expiration timestamp |
| `response_count` | Number of times the URL has been used |
| `last_response_status` | Result of the most recent POST |
| `status` | `RECEIVED`, `ACKED`, `PROCESSING`, `RESPONDED`, `EXPIRED`, `FAILED` |

You do not need to store the full URL in ordinary database tables. If a worker needs it after a restart, encrypt the URL or store it in a temporary secret store with a short TTL, restricted read access, and automatic deletion after expiration. Never put the URL in plaintext queue messages if the broker has multiple consumer groups or logs payloads.

Before each POST, verify the URL is not expired and `response_count` is below the limit. Use an atomic update so two workers cannot both consume the final slot. Record an attempt before or in the same transaction as the send per your state model; on timeout, the state may become `UNKNOWN` because you do not know whether Slack received the response.

Do not use a response URL to update a status card every second. Batch minor updates and respond only on meaningful state transitions. If many updates are needed over a long period, save the message reference and use `chat.update`.

## 14. Handling timeouts, errors, and retries

POSTing to a response URL is a network operation. It can encounter timeouts, HTTP 4xx/5xx errors, or unexpected responses. Because every call consumes from a limited budget, retries must be cautious.

| Result | Action |
|---|---|
| HTTP 2xx | Mark the response as accepted by Slack per HTTP result |
| HTTP 400 | Check JSON/schema/fields; do not blindly retry the exact same payload |
| HTTP 403/404 or expired URL error | Mark URL unusable; fall back to Web API if message reference and permissions exist |
| HTTP 429 | Honor `Retry-After` if provided; check remaining response URL budget |
| HTTP 5xx | Limited retry if URL is still valid and budget remains |
| Timeout after sending request | Mark `UNKNOWN`; avoid blind retry as it might duplicate the response |
| Exceeded 5 uses or 30 minutes | Stop using the URL; switch to appropriate Web API or end flow |

Not all response URL errors share the exact same JSON body structure as the Slack Web API. Check the HTTP status and endpoint response body; do not assume an `ok` field is present in every case. Never retry infinitely and never reuse a URL after expiration.

If falling back to `chat.update`, you must have a valid `channel` and `ts`, ownership permission to update the message, and proper token scopes. For ephemeral responses or messages not manageable via `chat.update`, do not assume fallback will work.

## 15. Securing response URLs

`response_url` is a capability URL. Anyone possessing the URL can send responses in that interaction context until it expires or exhausts its usage cap. Protect it strictly:

- Use only after verifying the Slack signature and request timestamp.
- Never write the URL to logs, trace attributes, exception messages, analytics, or metric labels.
- Never return the URL to browsers/clients or post it inside Slack messages.
- Never accept URLs from user-submitted forms or query parameters.
- Enforce HTTPS scheme and Slack hostname allowlists.
- Do not follow redirects to disallowed hosts.
- Encrypt if temporary storage is needed; set a TTL no longer than the URL's lifetime.
- Restrict which service accounts/workers can read the URL.
- Delete the URL after completion, expiration, or budget exhaustion.

Never treat the URL as user identity or proof that the clicker is authorized for the business action. After verifying the signature, still validate `user.id`, workspace, action ID, and user permissions for the incident/ticket. Slack proves the request came from Slack; the application must still verify what the user is permitted to do in its own system.

## 16. Ephemeral or in-channel response?

Choose `response_type` based on who needs to see the content:

| Type | Who sees it | Example |
|---|---|---|
| `ephemeral` | The user who performed the interaction | "You do not have permission to claim this incident" or private confirmation |
| `in_channel` | Channel members | Announce that the incident was claimed or resolved |
| `replace_original` | Viewers of the original message see replacement content | Replace the button with `ACKNOWLEDGED` status |
| `delete_original` | Original message is deleted | Delete a temporary prompt when finished and no channel record is needed |

Never expose authentication errors, personal data, or clicker-only messages using `in_channel`. If the content is useful to the whole channel, use an in-channel response or update the original message clearly. For incidents needing an audit trail, prefer updating status over deleting the message.

## 17. Handling duplicate interactions and concurrent clicks

A button can be clicked by multiple people nearly simultaneously. Slack sends multiple interaction requests; the backend must not execute the same business operation multiple times just because multiple response URLs exist.

Required safeguards:

- Use an internal idempotency key based on business key and action, e.g., `(incidentId, acknowledge)`.
- Update incident state using transactions/optimistic locking.
- Only the first person who successfully transitions `OPEN → ACKNOWLEDGED` becomes owner if business rules require a single owner.
- Remaining requests receive an appropriate reply, e.g., "Incident was already claimed by ...".
- Each interaction has its own response URL; never use an earlier clicker's URL for a later clicker.
- Never let two workers update the original message with conflicting states without revision control.

Example: two engineers click "Claim" at the same time. The database transaction lets only one claim the incident. The winner gets a confirmation response; the other receives an ephemeral response stating the incident was claimed by their colleague. The root message is updated once with the official owner. This avoids two people thinking they own it and avoids competing updates.

## 18. Composite example: incident claim button

A bot posts a Block Kit message for incident `INC-2081` with an `acknowledge_incident` button. When an on-call engineer clicks the button, Slack POSTs the interaction payload to the Spring endpoint, including `response_url`, `user`, `channel`, `message`, and `actions`.

The controller verifies `X-Slack-Signature` on the raw body, checks the timestamp is within the allowed window, and parses the payload. The backend verifies the user belongs to the on-call group and the incident is still in `OPEN` state. It records the claim operation in the database/outbox, stores the encrypted response URL with a short TTL, and returns HTTP 200 within 3 seconds.

The worker reads the job and confirms the response URL has not expired and has remaining uses. The worker POSTs `replace_original: true` with new Block Kit blocks showing `ACKNOWLEDGED`, the owner, and the claim timestamp. If the channel needs a separate update about a milestone, the worker can send one `in_channel` response within the remaining budget. Avoid firing response URL calls repeatedly for minor incremental updates.

Two hours later, the incident is resolved. The original interaction's response URL has expired. The application calls `chat.update` with the bot token, stored channel ID, and `ts` to update the root message to `RESOLVED`. To log a timeline entry, it calls `chat.postMessage` with the root's `thread_ts`. Operations after expiration never try to reuse the expired response URL.

If POSTing to the response URL times out, the worker marks the result as unknown and checks budget/state before retrying. If the URL is expired or out of uses, the system uses `chat.update` when message reference and permissions permit. The entire URL is kept confidential; logs record only interaction ID, action ID, processing status, and sanitized error codes.

## 19. Implementation checklist

- [ ] Enable Interactivity and configure the Request URL to the Spring endpoint.
- [ ] Verify the Slack signature on the raw request body before parsing the payload.
- [ ] Validate the request timestamp to mitigate replay attacks.
- [ ] ACK the interaction within 3 seconds.
- [ ] Use `response_url` only when the payload is verified and includes this field.
- [ ] Protect the URL like a temporary secret; never log or return it to clients.
- [ ] Track the 5-uses / 30-minute limit per URL.
- [ ] Explicitly choose `ephemeral`, `in_channel`, `replace_original`, or `delete_original`.
- [ ] Use `chat.update` for app-managed messages beyond the response URL window.
- [ ] Use `chat.postMessage` for new messages or thread replies.
- [ ] Persist `channel` and `ts` of the original message when long-term updates are needed.
- [ ] Handle timeouts/`UNKNOWN` states and avoid blind retries that duplicate responses.
- [ ] Check user permissions for the business action, not just the Slack signature.
- [ ] Test multiple users clicking the same action and concurrent updates.

## 20. Testing response URLs and message updates

Unit tests for signature verifier:

- Valid signature and fresh timestamp are accepted.
- Invalid signature is rejected.
- Stale or malformed timestamp is rejected.
- Changing one byte of the raw body invalidates the signature.
- Signature comparison uses constant-time comparison.

Unit tests for interaction handler:

- Payload with a valid `response_url` is temporarily stored and ACKed quickly.
- Payload without `response_url` takes the Web API branch or is rejected per action type.
- Unauthorized user cannot claim the incident.
- Duplicate requests do not execute business logic twice.
- Response URL does not appear in logs or metrics.

Unit tests for response client:

- `replace_original` produces valid JSON and POSTs to the verified URL.
- `delete_original` is never sent simultaneously with `replace_original`.
- `response_type` is used only for appropriate new responses.
- Non-allowlisted hosts or non-HTTPS schemes are rejected.
- HTTP 4xx/5xx are classified; timeouts transition to `UNKNOWN`.
- Usage counter prevents more than 5 uses within 30 minutes.
- Expired URLs are never reused.

Integration tests:

- Trigger test interactions in a development workspace.
- Verify ACK reaches Slack within the required deadline.
- Verify ephemeral responses appear only to the clicker.
- Verify in-channel responses appear in the channel.
- Verify `replace_original` replaces the target message.
- After the response URL window expires, confirm `chat.update` uses the stored message reference.
- Verify the bot only updates messages its identity has permission to manage.

Never use production response URLs in automated tests; URLs are temporary capabilities with strict usage caps. Use a mock server or a test workspace with fresh interactions for each test.

`response_url` is a fast way to respond tied to a specific interaction. When its message scope, expiration, and usage limits are well understood, the application can accurately update the original message or reply to the clicker. For longer lifecycles, persist the message reference and transition to the Slack Web API; for new messages or thread replies, use `chat.postMessage`. Combining signature verification, fast ACK, URL protection, and retry control enables a Java/Spring system to handle Slack interactions safely, in context, and without duplicate notifications.

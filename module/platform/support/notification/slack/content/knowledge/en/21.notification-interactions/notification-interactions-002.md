# Enabling Interactivity and Binding `action_id` to Handlers

## 1. Interactivity turns a message into the start of a workflow

A Slack message can simply provide information to read, or it can allow recipients to take action right inside the conversation. For example, a support agent clicks **Claim**, an on-call engineer selects a priority level, a manager picks an assignee, or an engineer confirms investigation has started.

Block Kit provides interactive components such as buttons, select menus, date pickers, checkboxes, and radio buttons. When a user interacts with a configured component, Slack sends an interaction payload to the application's Request URL. The backend receives the payload, verifies the request, identifies the action using `action_id`, checks business permissions, and executes the processing.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, Slack Web API, Slack SDK, and Block Kit to deliver notifications to the right recipients. Incoming Webhooks only send content; to receive interactions from buttons or select menus, the Slack app needs Interactivity enabled and a callback endpoint. Enabling this setting only opens the callback channel; the application still must verify signatures, route actions, and check permissions on the backend.

## 2. Overall interaction flow

A Block Kit interaction typically follows this flow:

1. The application sends a message containing an interactive element, such as a button with an `action_id`.
2. A user clicks the button or selects a value in Slack.
3. Slack sends an HTTP POST to the configured Interactivity Request URL.
4. The backend verifies `X-Slack-Signature` and `X-Slack-Request-Timestamp` against the raw request body.
5. The backend reads the `payload` form field, parses the JSON, and identifies `type` and `actions`.
6. The router looks up the handler registered for `action_id`.
7. The handler verifies the workspace, user, business object, and execution permissions.
8. The backend persists the result or enqueues the job; the endpoint returns a fast ACK to Slack.
9. If needed, the application updates the message, posts a reply, or opens a modal according to the corresponding flow.

```mermaid
sequenceDiagram
    participant U as Slack user
    participant S as Slack
    participant C as Spring interaction endpoint
    participant R as Action router
    participant H as Business handler
    participant DB as Application database
    U->>S: Click button / choose option
    S->>C: POST signed interaction payload
    C->>C: Verify signature and timestamp
    C->>C: Parse payload after verification
    C->>DB: Persist inbox item if new
    C-->>S: HTTP 200 ACK
    DB->>R: Worker reads accepted action
    R->>H: Dispatch by action_id
    H->>DB: Authorize and update business state
    H-->>S: Optional Slack response/update via API
```

ACK and business processing are two distinct milestones. Slack needs a fast HTTP response; the business work can be processed after the callback has been durably persisted.

## 3. Enabling Interactivity & Shortcuts in the Slack app

In the Slack app settings:

1. Open the project's Slack app management page.
2. Go to **Interactivity & Shortcuts**.
3. Turn on **Interactivity**.
4. Enter the **Request URL** pointing to the backend's public HTTPS endpoint, e.g., `https://api.example.com/integrations/slack/interactions`.
5. Save the configuration and verify the endpoint is reachable from Slack.
6. Deploy the callback endpoint and verify signature checking before putting it into use.

The Request URL must point to the right environment, have a valid TLS certificate, and not require web browser login. Slack calls the endpoint via HTTP POST. When using multiple environments, each Slack app or installation must be configured explicitly so staging callbacks never hit the production backend.

Interactivity does not replace OAuth scopes used to send messages or call the Web API. If a handler needs to update a message, open a modal, or post a reply, the token must have the scopes required for that API method. Configuring a Request URL also does not automatically grant the bot access to channels.

## 4. Creating interactive elements and assigning `action_id`

A button can be placed in a section accessory or an actions block. For the backend to recognize the action, set a stable `action_id` and a `value` carrying the business identifier to process.

Example button in Block Kit:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Request CS-2048 is waiting for intake.*\nNo agent has been assigned yet."
  },
  "accessory": {
    "type": "button",
    "text": {
      "type": "plain_text",
      "text": "Claim"
    },
    "action_id": "assign_ticket",
    "value": "CS-2048"
  }
}
```

When a user clicks the button, the payload may contain `action_id: "assign_ticket"` and `value: "CS-2048"`. The backend uses `action_id` to select the handler; `value` indicates the target object of the action. `value` comes from the message and still must be validated against internal data.

A button with `url` opens a link when clicked. If the goal is only to open a web page, no backend click-action handling is required. For buttons that invoke business logic in the application, do not attach a URL instead of an action handler; use `action_id` and enable Interactivity.

## 5. Distinguishing `action_id`, `block_id`, `value`, and `callback_id`

These identifiers serve different roles:

| Field | Role | Usage |
| --- | --- | --- |
| `action_id` | Identifies the action type of an interactive element. | Used as the routing key to a registered handler, e.g., `assign_ticket`. |
| `block_id` | Identifies the block containing the element in a message/view. | Helps distinguish block position or version; never used in place of access control. |
| `value` | Value attached to the element by the app and sent back by Slack. | Passes a ticket ID or choice code; must be re-verified on the backend. |
| `callback_id` | Callback identifier of a modal/view in its corresponding interaction flow. | Used to route view submissions; does not replace a button's `action_id`. |

`action_id` should remain stable by behavior, independent of display text. For instance, changing the button label from "Nhận xử lý" to "Take ownership" does not require changing `assign_ticket` if the business action remains the same.

You can reuse the same `action_id` for the same behavior appearing across multiple messages. If you need to distinguish position, combine `block_id`, message timestamp, and business data. `block_id` should be unique within a message or view and updated appropriately when creating a new block version per Block Kit rules.

Never treat `action_id`, `block_id`, or `value` as proof that the user has permission. They only describe the UI and data previously sent by the application.

## 6. Payload Slack sends to the Request URL

Slack sends the interaction payload as `application/x-www-form-urlencoded`. The `payload` form field contains URL-encoded JSON. For a button click, the JSON typically has `type: "block_actions"` and an `actions` array.

Simplified example:

```json
{
  "type": "block_actions",
  "team": {
    "id": "T012ABCDEF"
  },
  "user": {
    "id": "U012ABCDEF"
  },
  "channel": {
    "id": "C012ABCDEF"
  },
  "message": {
    "ts": "1734081300.000200"
  },
  "actions": [
    {
      "action_id": "assign_ticket",
      "block_id": "ticket_actions_v1",
      "value": "CS-2048",
      "action_ts": "1734081400.000300",
      "type": "button"
    }
  ],
  "response_url": "https://hooks.slack.com/actions/example",
  "trigger_id": "12345.67890.example"
}
```

Real payloads may include additional or omitted fields depending on the element type and interaction type. `selected_option`, `selected_options`, `selected_date`, `view`, `container`, `response_url`, or `trigger_id` only appear in applicable contexts. Do not deserialize every field as required.

A single Request URL can receive multiple payload types, not just `block_actions`. If the app uses modals, it may receive `view_submission` or `view_closed`; if it uses shortcuts, it may receive the corresponding payloads. A top-level router should inspect `type` before dispatching to the appropriate handler.

## 7. Verifying the Slack signature before parsing the payload

Slack signs requests using the app's Signing Secret. The backend needs to verify two headers:

- `X-Slack-Request-Timestamp`: the timestamp when Slack generated the request.
- `X-Slack-Signature`: the HMAC signature of the request body.

Verification steps:

1. Read the raw request body as exact bytes.
2. Check that the timestamp is valid and the request is not too old; Slack recommends a 5-minute window to prevent replay attacks.
3. Construct the base string `v0:{timestamp}:{raw_request_body}`.
4. Compute HMAC-SHA256 using the Signing Secret.
5. Compare the computed signature with the header using a constant-time comparison.
6. Only after the signature is valid, parse the `payload` form field and process the JSON.

Do not parse JSON and re-serialize it before verification. Whitespace order, encoding, and escaping may change, causing the signature to no longer match. Also do not use a bot token or Incoming Webhook URL in place of the Signing Secret.

Java verifier example:

```java
public final class SlackSignatureVerifier {
    private final byte[] signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(String signingSecret, Clock clock) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(String timestamp, String signature, byte[] rawBody) {
        if (timestamp == null || signature == null || rawBody == null) {
            return false;
        }

        final long requestEpoch;
        try {
            requestEpoch = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long ageSeconds = clock.instant().getEpochSecond() - requestEpoch;
        if (Math.abs(ageSeconds) > 300) {
            return false;
        }

        try {
            String base = "v0:" + timestamp + ":"
                + new String(rawBody, StandardCharsets.UTF_8);
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(base.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                signature.getBytes(StandardCharsets.UTF_8)
            );
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot verify Slack signature", ex);
        }
    }
}
```

The example uses `HexFormat`, available since Java 17. In production, the Signing Secret must be loaded from a secret manager—never hard-coded or committed to the repository. Server clocks must be NTP-synchronized; large clock skew can cause valid requests to be rejected.

## 8. Receiving callbacks in Spring MVC

Because the signature is computed over the raw body, the endpoint should read the bytes first before parsing the form. Do not use `@RequestParam("payload")` to parse the body before verification.

Simplified controller example:

```java
@RestController
public class SlackInteractionController {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final InteractionInbox inbox;

    public SlackInteractionController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            InteractionInbox inbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inbox = inbox;
    }

    @PostMapping(
        path = "/integrations/slack/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(HttpServletRequest request) throws IOException {
        byte[] rawBody = request.getInputStream().readNBytes(MAX_BODY_BYTES + 1);
        if (rawBody.length > MAX_BODY_BYTES) {
            return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        boolean valid = verifier.isValid(
            request.getHeader("X-Slack-Request-Timestamp"),
            request.getHeader("X-Slack-Signature"),
            rawBody
        );
        if (!valid) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        String payloadJson = FormPayload.extractPayload(rawBody);
        JsonNode payload = objectMapper.readTree(payloadJson);
        inbox.storeIfNew(payload);

        return ResponseEntity.ok().build();
    }
}
```

`FormPayload.extractPayload` is an application helper to extract the `payload` field from form-urlencoded data and URL-decode the value. `InteractionInbox.storeIfNew` must persist the verified payload to a durable database/queue with an idempotency key before the controller returns HTTP 200. If durable persistence fails, return a server error so Slack can retry using its retry mechanism; on redelivery, the inbox must detect the duplicate request.

The body limit in the example is 1 MiB to prevent oversized requests from consuming resources; adjust it based on actual payloads and reverse proxy configuration. Ensure no filter or middleware reads and alters the body before the verifier runs. With WebFlux, the API for preserving raw bytes and verifying signatures differs, but the principle remains the same.

## 9. ACK within Slack's required deadline

Slack requires the endpoint to acknowledge an interaction within roughly **3 seconds**. If the backend runs complex database operations, calls external services, or executes a long workflow before responding, Slack may consider the callback unacknowledged and send retries.

A safe approach:

1. Verify signature and timestamp.
2. Parse the payload and validate minimal structure.
3. Write the interaction to a durable inbox with a unique key.
4. Return HTTP 200 immediately after the write succeeds.
5. A worker executes the business logic afterward and updates Slack if needed.

Do not return HTTP 200 before persisting the job if the system must guarantee no lost actions. Conversely, do not wait for all business logic to finish before ACKing. The goal is fast durable persistence followed by asynchronous processing.

If the endpoint does not return 2xx in time, Slack may resend the request with retry headers such as `X-Slack-Retry-Num` and `X-Slack-Retry-Reason`. Treat these headers as diagnostic information; the application's idempotency mechanism remains the primary protection against duplicate processing.

## 10. Routing `action_id` to handlers

Avoid writing a long `if/else` chain in the controller for each button. Build a registry of explicitly registered handlers. Each handler declares `actionId()` and the corresponding business logic.

Example contract:

```java
public interface SlackActionHandler {
    String actionId();

    void handle(SlackActionContext context);
}
```

The registry can be constructed from Spring beans:

```java
@Component
public class SlackActionRouter {
    private final Map<String, SlackActionHandler> handlers;

    public SlackActionRouter(List<SlackActionHandler> registeredHandlers) {
        this.handlers = registeredHandlers.stream().collect(
            Collectors.toUnmodifiableMap(
                SlackActionHandler::actionId,
                Function.identity()
            )
        );
    }

    public void dispatch(String actionId, SlackActionContext context) {
        SlackActionHandler handler = handlers.get(actionId);
        if (handler == null) {
            throw new UnknownSlackActionException(actionId);
        }
        handler.handle(context);
    }
}
```

`Collectors.toUnmodifiableMap` catches duplicate action IDs at context startup, surfacing configuration errors early. In real systems, you can record unsupported actions and return a valid ACK so Slack does not retry a payload the application cannot handle, while raising an internal alert.

Do not use `action_id` from the payload to dynamically look up beans or invoke arbitrary methods via reflection. A static registry acts as an allowlist of actions permitted by the application.

## 11. Creating a Spring handler for an action

Example handler for claiming a ticket:

```java
@Component
public class AssignTicketActionHandler implements SlackActionHandler {
    private final TicketService tickets;
    private final SlackActionAuthorization authorization;

    @Override
    public String actionId() {
        return "assign_ticket";
    }

    @Override
    public void handle(SlackActionContext context) {
        authorization.requireCanAssign(
            context.teamId(),
            context.userId(),
            context.tenantId()
        );

        String ticketId = context.value();
        tickets.assignToCurrentUser(ticketId, context.userId());
    }
}
```

This is an architectural example; `SlackActionContext`, `SlackActionAuthorization`, and `TicketService` are application-defined types. The handler must load the ticket from the database, verify the ticket belongs to the right tenant, confirm its status still allows claiming, and check user permissions. Never treat `value` as proof that the ticket belongs to the tenant sent in the payload.

If the ticket was claimed by someone else between the time the message was posted and the time the button was clicked, the service needs concurrency control or compare-and-set. A stale action click must never overwrite newer state.

## 12. Parsing `block_actions` and element types

A `block_actions` payload contains an `actions` array; depending on the element type, each action may contain different data fields.

| Element | Data typically read | Processing example |
| --- | --- | --- |
| Button | `action_id`, `value`, `action_ts` | Claim ticket, confirm task, start workflow. |
| Static select | `action_id`, `selected_option.value` | Choose owner or severity. |
| Multi-select | `action_id`, `selected_options` | Select multiple labels or groups. |
| Date picker | `action_id`, `selected_date` | Pick a due date or maintenance date. |
| Checkbox | `action_id`, `selected_options` | Check one or more items. |
| Radio buttons | `action_id`, `selected_option.value` | Select one option. |
| Overflow menu | `action_id`, `selected_option.value` | Choose an additional operation. |

Do not assume every action has `value` in the same place. Parse according to element type and validate required fields. For select menus, the chosen value is still untrusted input; verify it belongs to the current allowed options list and that the user is authorized to choose it.

## 13. Idempotency and handling interaction retries

Slack may retry an interaction if the endpoint fails to respond in time or encounters transport errors. A user may also click multiple times if the UI has not updated yet. If a handler performs actions such as claiming a ticket, approving a request, or re-running a job, duplicate processing can cause serious side effects.

Build an idempotency key from stable payload fields, for example:

```text
team.id + user.id + message.ts + action_id + action_ts
```

Store the key with a unique constraint in the interaction inbox table. When a duplicate payload arrives, do not re-run business logic; simply ACK after confirming the request was already stored or processed. If a message has multiple actions in the same payload, generate a separate key per action or store the whole envelope and process each action once.

Idempotency at the interaction endpoint does not replace business-level idempotency. For instance, a handler calling an external payment system still needs its own request ID or deduplication mechanism at the target service. If a worker crashes after the external service processed the call but before updating the database, reconciliation or an API-level idempotency key is required.

## 14. Verifying identity and permissions before executing an action

An interaction payload contains fields such as `team.id`, `user.id`, `channel.id`, `message.ts`, and `value`. They establish context, not authorization proof.

Before processing, verify:

- The Slack signature is valid and the timestamp falls within the allowed window.
- `team.id` matches the Slack installation mapped to the tenant.
- `user.id` is a linked user who is still active in the system.
- `channel.id` and the message belong to an approved destination.
- The notification or business object belongs to the right tenant.
- The current state still allows the action.
- The user has permission to perform the action under the application's RBAC/ABAC rules.
- `action_id` is in the allowlist and `value` passes schema validation.

Never rely solely on the fact that the user could see the button in Slack. A message might have been forwarded, a user might have left the group, or business permissions might have changed after the message was posted. The backend is always the final authority.

## 15. Responding after handling an action

After ACKing an interaction, the application can update the message or send results as needed:

- Use `chat.update` when the original message needs to change, e.g., updating status from `OPEN` to `ASSIGNED`.
- Use `chat.postMessage` with `thread_ts` when logging progress or posting results in a thread.
- Use `response_url` if provided in the payload and the interaction type supports responding via that URL.
- Use `views.open` with `trigger_id` when opening a modal; `trigger_id` has a very short lifespan and must be used promptly.

Do not store `response_url` or `trigger_id` as long-lived credentials. They are short-lived capabilities tied to the interaction. Do not call an API to update the message just to acknowledge an action if the message state does not need to change.

If an asynchronous action takes a long time, you can ACK immediately after writing to the inbox, and have the worker update the message upon completion. The response should state clearly whether the action was merely accepted or completed; never display "Processed" when the backend has only received the request.

## 16. Distinguishing ACK, `response_url`, and `trigger_id`

These three mechanisms are often confused:

| Mechanism | Purpose | Notes |
| --- | --- | --- |
| HTTP ACK | Confirms Slack delivered the interaction to the endpoint. | Must be returned within ~3 seconds; does not mean business work is done. |
| `response_url` | Sends a message response according to payload capabilities. | Use only when provided in payload; obey Slack's limits and expiration. |
| `trigger_id` | Initiates certain follow-up interactions such as opening a modal. | Very short lifespan; must be used immediately within the interaction flow. |

An ACK is not a new message and does not automatically update the message containing the button. If you want to change button content after an action succeeds, call the message update API or use the appropriate response mechanism.

## 17. Structuring Slack SDK and Spring by responsibility boundaries

Components can be organized as follows:

| Component | Responsibility |
| --- | --- |
| `SlackInteractionController` | Reads raw body, verifies signature, parses minimal payload, and ACKs. |
| `SlackSignatureVerifier` | Validates timestamp and HMAC-SHA256. |
| `InteractionInbox` | Persists verified payloads, deduplicates, and supplies jobs to workers. |
| `SlackActionRouter` | Maps `action_id` to allowlisted handlers. |
| `SlackActionHandler` | Executes a single business action and checks permissions. |
| `SlackApiClient` | Calls `chat.update`, `chat.postMessage`, `views.open`, or other APIs when permitted. |
| `InteractionAudit` | Records who performed the action, on which object, and with what outcome. |

The controller should not contain ticket assignment, approval, or order update logic. Handlers should not read raw HTTP requests or verify signatures themselves. Giving each class a single responsibility makes unit testing independent and prevents skipping security checks when adding new actions.

If the project uses Slack Bolt for Java, handlers can be declared by `action_id` using Bolt's API. However, when integrating directly with Spring MVC, you can still use a controller and registry as shown above. Do not mix two request-handling models on the same endpoint without clearly defining which layer handles ACK and request verification.

## 18. Error handling and operational observability

Common errors:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Button renders, but clicks do not reach backend | Interactivity not enabled or Request URL wrong/unreachable. | Check Interactivity & Shortcuts, HTTPS, and endpoint availability. |
| Backend returns 401 | Wrong Signing Secret, signature mismatch, or raw body altered. | Verify the right app secret and preserve raw bytes. |
| Request rejected for stale timestamp | Server clock skewed or callback arrived too late. | Sync NTP and inspect proxies/queues in front of the endpoint. |
| Slack retries the same payload | Slow endpoint ACK, network error, or non-2xx response. | Persist to inbox fast, ACK on time, and deduplicate. |
| Handler not found | Unregistered `action_id` or legacy payload. | Log unsupported action, check message version, and update registry. |
| Handler reports unauthorized | Invalid user, tenant, resource, or business state. | Reject action and write audit; never trust payload `value`. |
| Modal fails to open | `trigger_id` expired or token lacks required scope. | Use trigger promptly and inspect scopes/API response. |

Logs should contain internal interaction ID, team/workspace ID, user ID, action ID, channel ID, message timestamp, verification result, and handler status. Never log the Signing Secret, bot token, `response_url`, `trigger_id`, or full payloads containing sensitive data.

Useful metrics include callbacks received, invalid signatures, ACK latency, retries, duplicates, unhandled actions, handler failures, and business processing duration. Alert when ACK latency approaches the 3-second limit or when invalid-signature requests spike unexpectedly.

## 19. End-to-end interactivity testing

Unit tests:

- Valid signatures are accepted; invalid signatures or missing headers are rejected.
- Timestamps outside the 5-minute window are rejected.
- The verifier uses the exact raw body, not re-parsed/re-serialized JSON.
- The form parser extracts the `payload` field properly and handles URL encoding.
- `action_id` maps to the right handler; unknown action IDs do not invoke arbitrary handlers.
- `value`, user, team, channel, and business state are validated.
- Idempotency keys prevent an interaction from being processed twice.
- The endpoint writes to the inbox before ACKing and responds quickly.

Integration tests:

- Enable Interactivity on a test Slack app and configure the staging Request URL.
- Trigger a button click and verify the `block_actions` payload arrives at the right endpoint.
- Test select menus, date pickers, or checkboxes with their respective payload fields.
- Verify the handler updates data for the right tenant and records an audit entry.
- Simulate a Slack retry by replaying the same payload.
- Verify the response message or `chat.update` after the action succeeds.
- Test cases where the bot/user loses permissions or the message is stale.

Never test by triggering actions that approve, pay, or delete production data. Use test workspaces, channels, and test business objects.

## 20. Pre-production interactivity checklist

- [ ] Interactivity & Shortcuts is enabled and Request URL is public HTTPS.
- [ ] Endpoint accepts `application/x-www-form-urlencoded` and reads raw body before parsing.
- [ ] Signing Secret is loaded from a secret manager; bot token is not used for signature verification.
- [ ] `X-Slack-Signature` is verified with HMAC-SHA256 and constant-time comparison.
- [ ] Timestamp is checked within a 5-minute window; server clock is synchronized.
- [ ] Payload is durably persisted before ACKing within ~3 seconds.
- [ ] Retries are deduplicated using a stable idempotency key.
- [ ] `action_id` routes via a handler allowlist; no dynamic bean/method invocation from payload.
- [ ] `block_id`, `value`, `user.id`, `team.id`, `channel.id` are treated as untrusted input requiring verification.
- [ ] Handlers validate tenant, workspace, user, permissions, and business state.
- [ ] `response_url` and `trigger_id` are not stored/logged as long-lived secrets.
- [ ] Audit logging, metrics, unit tests, and integration tests on a test workspace are in place.

## 21. Key principles to remember

To receive interactions from Block Kit, enable Interactivity & Shortcuts and configure an HTTPS Request URL. Each interactive element needs a stable `action_id` so the backend can route to a registered handler. `action_id` identifies the action type; `block_id` identifies the block; `value` carries business data; none of these replace permission checks.

The Spring endpoint must verify `X-Slack-Signature` and the timestamp against the raw request body using the Signing Secret before parsing the payload. Persist the interaction into a durable inbox, deduplicate retries, and ACK within ~3 seconds. A worker then routes by allowlisted `action_id`, validates workspace, tenant, user, resource, and current state, and only then executes business logic. Separating controller, verifier, inbox, router, and handler keeps the Java/Spring system safe, testable, and extensible when handling actions.

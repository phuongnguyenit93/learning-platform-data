# The `block_actions` Payload and User, Workspace, and Message Context

## `block_actions` describes an operation on Block Kit

When a user clicks a button, selects an option, or changes an interactive element in Block Kit, Slack sends an interaction payload to the Request URL configured under **Interactivity & Shortcuts** in the Slack app. For actions originating from a message, the payload typically has `type: "block_actions"`.

The payload indicates who performed the action, which app/workspace received it, which action was triggered, and which message or view contains the component. The Java/Spring backend needs to read this information to route to the appropriate handler, identify the right business object, and respond to Slack.

Do not treat the payload as a simple object containing only `user` and `value`. An interaction can carry multiple layers of context:

- **App and workspace:** `api_app_id`, `team`, `enterprise`, `is_enterprise_install`.
- **Actor:** `user`.
- **Action location:** `container`, `channel`, `message`, or `view` depending on the surface.
- **Triggered action:** `actions` array with `action_id`, `block_id`, `type`, `value`, and corresponding selection data.
- **Form state:** `state.values` when the interaction includes input state.
- **Response capabilities:** `trigger_id` and/or `response_url` when provided by the interaction type.

```mermaid
flowchart TD
    A[User interacts with Block Kit] --> B[Slack sends block_actions]
    B --> C[Spring endpoint receives raw form body]
    C --> D[Verify Slack signature]
    D --> E[Parse JSON in payload field]
    E --> F[Check app, workspace, and user]
    F --> G[Read action_id, value, and state]
    G --> H[Read message or view context]
    H --> I[Persist command and acknowledge]
    I --> J[Business handler checks permissions and state]
```

For the Java/Spring Slack notification module, `block_actions` is the input for processing user actions from a message or view. It is not proof that business processing is complete; the backend must still verify identity, permissions, and object state in the source system.

## General shape of the payload

Slack sends Interactivity requests as `application/x-www-form-urlencoded`. The `payload` field contains URL-encoded JSON. The backend must keep the raw body intact to verify `X-Slack-Signature`, and only then decode the `payload` field and parse the JSON.

A simplified message button payload may look like this:

```json
{
  "type": "block_actions",
  "api_app_id": "A0123456789",
  "team": {
    "id": "T0123456789",
    "domain": "support-workspace"
  },
  "enterprise": null,
  "is_enterprise_install": false,
  "user": {
    "id": "U0123456789",
    "username": "an.nguyen",
    "team_id": "T0123456789"
  },
  "channel": {
    "id": "C0123456789",
    "name": "support-oncall"
  },
  "container": {
    "type": "message",
    "message_ts": "1734000000.000100",
    "channel_id": "C0123456789",
    "is_ephemeral": false
  },
  "message": {
    "type": "message",
    "user": "U_BOT12345",
    "ts": "1734000000.000100",
    "text": "Ticket SUP-4821 needs attention",
    "thread_ts": "1733999000.000050"
  },
  "actions": [
    {
      "action_id": "ticket_acknowledge",
      "block_id": "ticket_actions_v1",
      "type": "button",
      "action_ts": "1734000123.000200",
      "value": "SUP-4821"
    }
  ],
  "trigger_id": "1234567890.1234567890.abcdef",
  "response_url": "https://hooks.slack.com/actions/example"
}
```

This is a simplified illustrative example with sensitive values replaced. Real payloads may have extra fields, missing fields, or different structures depending on the element and surface. Do not treat every field in the example as required. The example also does not show the full structure of modal inputs or all select types.

### Request body differs from the inner JSON payload

A typical Interactivity request has a form body like:

```text
payload=%7B%22type%22%3A%22block_actions%22%2C...%7D
```

If a controller uses `@RequestBody String` and parses it directly as JSON, parsing will fail because the outer body is form-urlencoded. The correct sequence is:

1. Read the raw body unchanged.
2. Verify the signature against the raw body and timestamp header.
3. Parse form-urlencoded data to extract the `payload` value.
4. URL-decode the `payload` value exactly once.
5. Parse the JSON into a DTO or `JsonNode`.

Do not decode the entire body before verifying the signature. Slack computes the signature over the received raw body, not the decoded string or re-serialized JSON.

## App, workspace, and enterprise information

### `api_app_id`: which app received the interaction

`api_app_id` identifies the Slack app the interaction payload is directed to. The backend should compare this value against the app ID configured for the Request URL after verifying the request signature.

If one endpoint serves multiple Slack apps, the Signing Secret must be determined from a trusted route or registry before verification. Only then check `api_app_id` inside the verified payload. Never use an unverified `api_app_id` to pick a secret and immediately trust the payload.

The App ID is neither a bot token nor a workspace ID. Do not use it in place of `team.id` when looking up an installation.

### `team`: workspace sending the interaction

The `team` object typically contains `id` and may include `domain` or other metadata. `team.id` is the workspace ID to use in multi-workspace logic; `domain` is a display domain/slug that can change and should not be used as a key.

In some enterprise installation contexts, `team` may be absent or may not represent a single workspace. Therefore, do not assume `team.id` is always present. Handle null/missing fields according to installation type and event context.

### `enterprise` and `is_enterprise_install`

`enterprise` may contain the `id` and `name` of an Enterprise Grid. `is_enterprise_install` indicates whether the app is installed at the enterprise level in that payload's context.

Distinguish two things:

- A workspace can be a member of an Enterprise Grid.
- An app can be installed at the workspace level or at the enterprise level.

The fact that `team` belongs to an enterprise does not by itself prove the app is installed at the enterprise level. The resolver must use `is_enterprise_install` and the installation record saved from OAuth, while following each API method's policy.

An internal routing context might include:

```java
public record SlackInteractionContext(
    String appId,
    String teamId,
    String enterpriseId,
    boolean enterpriseInstall
) {}
```

This context is used to look up the installation and validate the tenant. Do not synthesize `teamId` from a channel name or infer `enterpriseInstall` solely because `enterpriseId` is non-null.

## User information: `user`

The `user` object describes the person who performed the interaction. Common fields include:

| Field | Meaning | Usage |
|---|---|---|
| `user.id` | Slack user ID of the person who clicked | Primary identifier for mapping to an internal account |
| `user.username` | Username/handle provided in certain payload formats | Display metadata; can change and should not be used as a key |
| `user.name` | Display name if present | Presentation only; not proof of stable identity |
| `user.team_id` | User's workspace context if provided | Used to check context, does not replace payload's `team.id` |

Not all payloads include all of these fields. Require `user.id` for operations that need an actor; explicitly handle cases where the user is missing or unmapped.

### The person clicking the button is not the message author

This is a critical distinction:

- Payload-level `user.id` is the person currently clicking the button or interacting with the element.
- `message.user` is the user ID of whoever sent the message, if sent by a user.
- `message.bot_id` or app metadata may indicate the message was posted by a bot/app.

In bot-sent alerts, `message.user` is not the person who clicked. Never use `message.user` to assign a ticket owner. The acting user must come from payload-level `user.id` and be mapped to a business account.

### Mapping a Slack user to an internal identity

A Slack user ID only identifies the actor in the Slack context. The support system still needs to map it to an internal user, check the tenant, and verify permissions. For example, a user might be able to read a channel but not be permitted to claim tickets for another team.

Recommended flow:

1. Extract verified `user.id` and workspace/enterprise context.
2. Look up the mapping from Slack user ID to an internal account linked through an authenticated flow.
3. Verify the account is active and belongs to the right tenant.
4. Check roles/permissions on the specific object.
5. Record the internal actor in the audit log when the state transition succeeds.

Never trust `username`, display name, or button `value` as authorization grounds. Never allow a user to supply someone else's Slack ID via client data.

## Message and interaction location information

### `channel`

The `channel` object usually has `id` and `name`. `channel.id` is the conversation identifier; `name` is display metadata only. In some contexts, the `channel` object may be absent or lack full details.

If an interaction originates from a message, `container.channel_id` may also provide the channel ID. Determine which field is guaranteed by the payload type being handled and verify consistency when both are present. Never route using `channel.name`.

### `container`

`container` describes where the interactive element lives. For a message action, it typically includes:

- `container.type`: container type, usually `message`.
- `container.channel_id`: channel containing the message.
- `container.message_ts`: timestamp of the message containing the action.
- `container.is_ephemeral`: indicates whether the message is ephemeral if the field is provided.

Interactions from modals or other surfaces may have different containers/contexts. Do not assume every `block_actions` payload has `container.type = message`.

### `message`

For actions originating from a message, the payload may contain a `message` object. Key fields to pay attention to:

| Field | Meaning |
|---|---|
| `message.ts` | Timestamp of the message containing the action |
| `message.thread_ts` | Timestamp of the root message if the message is in a thread |
| `message.user` | User who sent the message, if applicable |
| `message.bot_id` | Bot identity of the message if provided |
| `message.text` | Text content of the message |
| `message.blocks` | Posted Block Kit structure |
| `message.subtype` | Subtype if the message belongs to a special type |

`message.ts` identifies the current message; `message.thread_ts` identifies the thread root. Do not confuse `message.thread_ts` with the action timestamp or `container.message_ts`.

For bot-created messages, `message.user` may be absent or hold a bot user identity depending on the payload. Use payload-level `user.id` to identify who clicked; use `container`/`message` to identify where the button appeared.

### `view` in modal interactions

If the Block Kit element is inside a modal, the payload may include a `view` object instead of message context. Useful fields include:

- `view.id`: ID of the view.
- `view.callback_id`: ID defined by the application when opening the view.
- `view.private_metadata`: metadata string attached to the view by the application.
- `view.state.values`: current input data inside the view.
- `view.hash`: value used for version-controlled view updates.

`private_metadata` is application-provided data echoed back in the interaction; never use it to store secrets or bypass permission checks. `view.hash` helps protect view updates from overwriting newer state, but it is not a business idempotency key.

## The `actions` array: which element did the user interact with?

`actions` is an array describing one or more triggered actions. For buttons, selects, or interactive elements, each item may include these fields:

| Field | Meaning | Notes |
|---|---|---|
| `action_id` | ID assigned by the app to the element | Used to route to a handler; should be stable and meaningful |
| `block_id` | ID of the block containing the element | Helps locate the block instance in the message/view |
| `type` | Element type such as `button`, `static_select`, `users_select` | Determines which data fields to read |
| `action_ts` | Timestamp when the action occurred | Useful for auditing and distinguishing actions |
| `value` | Value attached by the app, if supported by the element type | Used as a reference; must be verified against the database |
| `text` | Display label of the element if provided | Never used as a key or for authorization |
| `selected_option` | Selected option in some select menus | Structure containing `value` and option text |
| `selected_options` | List of selected options in multi-select | May be empty or contain multiple items |
| `selected_user` / `selected_users` | User(s) chosen in a user select | This is the selected target, different from the interacting actor |
| `selected_channel` / `selected_conversation` | Selected channel/conversation | Must verify workspace and permissions |
| `selected_date` / `selected_time` | Selected date/time value | Must parse using the defined format and timezone |

Not every action contains all of the fields above. Read fields according to the element's `type` and handle null/missing fields. Slack may add element types or fields across Block Kit versions; parsers should tolerate unrecognized fields.

### `action_id` vs. `block_id` and `value`

- `action_id` identifies the type of action the backend must handle, e.g., `ticket_acknowledge`.
- `block_id` identifies the block containing the element, e.g., `ticket_actions_v1`.
- `value` carries application data attached to the element, e.g., ticket ID `SUP-4821`.

Button example:

```json
{
  "type": "button",
  "action_id": "ticket_acknowledge",
  "block_id": "ticket_actions_v1",
  "text": {
    "type": "plain_text",
    "text": "Claim"
  },
  "value": "SUP-4821"
}
```

The backend should use `action_id` to choose the handler, then check whether `value` is a valid ticket ID and matches the stored message context/record. Do not use the label "Claim" to decide the action because labels can change or be localized.

### Handling different action types by their specific schemas

For example, with a select element, the payload may include `selected_option`:

```json
{
  "action_id": "ticket_priority",
  "block_id": "ticket_fields",
  "type": "static_select",
  "selected_option": {
    "text": {
      "type": "plain_text",
      "text": "P1 - High"
    },
    "value": "P1"
  }
}
```

For multi-select, read `selected_options` and validate each value against the permitted choices list. For user select, `selected_user` is the person chosen in the control, not the person clicking; the actor is still payload-level `user.id`.

For datepickers/time pickers, read the appropriate date/time field and convert it to a timezone-aware temporal type per business rules. Never rely on the JVM's default timezone to interpret date/time values.

## `state.values`: input data in Block Kit

When a message or modal contains input elements, the payload may include `state.values`. This is a nested structure keyed by `block_id` and then `action_id`; each input has an object with `type` and the corresponding value field.

Simplified example:

```json
{
  "state": {
    "values": {
      "ticket_details_block": {
        "resolution_note": {
          "type": "plain_text_input",
          "value": "Contacted user and confirmed resolution."
        },
        "resolution_type": {
          "type": "static_select",
          "selected_option": {
            "text": {
              "type": "plain_text",
              "text": "Resolved"
            },
            "value": "resolved"
          }
        }
      }
    }
  }
}
```

Do not assume `state.values` always exists or contains every input. A simple button click might not send state. For modal inputs, read `view.state.values` from the corresponding payload. Validate `block_id`, `action_id`, `type`, and value before passing them into a business command.

### Do not depend on JSON object key order

`state.values` is a nested map; do not grab the first entry and assume it is the input to process. Look up the exact `block_id` and `action_id` keys defined in the Block Kit builder. If a required key is missing, return an appropriate validation error and do not perform business changes.

## `trigger_id` and `response_url` are temporary response capabilities

### `trigger_id`

`trigger_id` is a short-lived value Slack issues for an interaction, typically used to open a modal or initiate a triggered interactive step. Trigger IDs expire very quickly, around **3 seconds**, and can only be used once.

If you need to call `views.open`, do so promptly upon receiving the interaction and never push the trigger ID into a long-lived queue. Do not store a trigger ID to use minutes later or reuse it across multiple requests. For long business processing, persist a separate command; do not rely on the trigger ID to resume the workflow later.

### `response_url`

`response_url` is a capability URL provided by Slack in some interactions for the application to send responses tied to the message. Depending on payload type and surface, this field may be absent. It is neither a permanent Incoming Webhook URL nor a business page URL.

Treat `response_url` as a temporary secret:

- Do not log it in full in logs, traces, metrics, or error reports.
- Do not send it to clients or other users.
- Do not persist it long-term in a database without an explicit requirement; if needed for background use, protect it like a credential and respect Slack's expiration window.
- Only use it for responses belonging to that interaction and within Slack's allowed capabilities.
- Do not assume every interaction has a `response_url`.

When `response_url` is unavailable, the application can use the appropriate Web API to update the message if `channel`/`ts` are known and the token has permission.

## Verifying requests and parsing payloads in Spring

Slack Interactivity sends a form-urlencoded body with a `payload` field. Before parsing JSON, the backend must verify `X-Slack-Signature` and `X-Slack-Request-Timestamp` against the raw body using the app's Signing Secret. Do not use the legacy `token` field in the payload as request authentication.

Processing flow:

1. Read the raw body as bytes and the signature headers.
2. Verify HMAC-SHA256, timestamp against replay, and constant-time signature equality.
3. Decode form-urlencoded data to extract `payload`.
4. Parse JSON into a `JsonNode` or DTO with optional fields.
5. Verify `type == "block_actions"`.
6. Validate `api_app_id`, `team.id`/`enterprise.id`, and `is_enterprise_install` against the configured installation.
7. Extract `user.id`, `actions`, and message/container or view context.
8. Persist the command durably before acknowledging if asynchronous processing is needed.

### Example parsing form-urlencoded after verification

```java
public String extractPayloadJson(byte[] rawBody) {
    String form = new String(rawBody, StandardCharsets.UTF_8);

    for (String pair : form.split("&")) {
        int separator = pair.indexOf('=');
        String rawKey = separator >= 0 ? pair.substring(0, separator) : pair;
        String rawValue = separator >= 0 ? pair.substring(separator + 1) : "";

        String key = URLDecoder.decode(rawKey, StandardCharsets.UTF_8);
        if ("payload".equals(key)) {
            return URLDecoder.decode(rawValue, StandardCharsets.UTF_8);
        }
    }

    throw new IllegalArgumentException("Missing Slack payload form field");
}
```

The function above is an example for simple form bodies. In a real application, use the framework's form-urlencoded parser or a well-tested library to consistently handle encoding, `+` signs, Unicode characters, and repeated fields. Do not parse forms by splitting strings if the endpoint must support all complex encoding cases.

### Using `JsonNode` for payloads with many variants

A rigid DTO with every field required may fail when Slack sends payloads from another element type. You can parse with `JsonNode` first, inspect fields based on `type`, and then map to a normalized internal DTO.

Example:

```java
JsonNode root = objectMapper.readTree(payloadJson);

if (!"block_actions".equals(root.path("type").asText())) {
    throw new UnsupportedInteractionException();
}

String appId = root.path("api_app_id").asText(null);
String userId = root.path("user").path("id").asText(null);
String teamId = root.path("team").path("id").asText(null);
String enterpriseId = root.path("enterprise").path("id").asText(null);
boolean enterpriseInstall = root.path("is_enterprise_install").asBoolean(false);

JsonNode actions = root.path("actions");
if (!actions.isArray() || actions.isEmpty()) {
    throw new IllegalArgumentException("block_actions has no actions");
}

JsonNode firstAction = actions.get(0);
String actionId = firstAction.path("action_id").asText(null);
String actionValue = firstAction.path("value").asText(null);
String actionTs = firstAction.path("action_ts").asText(null);
```

This example reads the first action for illustration. If the payload contains multiple actions, the application must iterate and process them according to the element contract rather than always assuming a single item. Validate required fields per specific handler; do not use `asText()` to turn missing fields into empty strings and proceed as though they were valid data.

## Normalizing the payload into an internal command

Do not couple all domain services directly to Slack's JSON structure. After verifying and parsing, build an internal command containing only the needed data:

```java
public record SlackBlockActionCommand(
    String appId,
    String workspaceId,
    String enterpriseId,
    boolean enterpriseInstall,
    String actorSlackUserId,
    String actionId,
    String actionValue,
    String blockId,
    String actionTimestamp,
    String channelId,
    String messageTs,
    String threadTs,
    String viewId
) {}
```

Fields may be null depending on the surface type. The command factory must define data source priority and verify consistency:

- Workspace context comes from `team.id` when present; enterprise context comes from `enterprise.id`.
- Actor comes from `user.id`, not from `message.user`.
- Action routing comes from `action_id`.
- Business reference comes from `value` or state fields depending on element type, then is verified against the database.
- Message context comes from `container` and `message`; view context comes from `view`.
- Do not copy `trigger_id` or `response_url` into a durable command if the worker does not need those temporary capabilities.

Persist the full raw payload only when there is an explicit audit requirement and retention/PII policies permit it. Normally, store correlation IDs, normalized fields, and sanitized metadata.

## Linking the action to the right message and thread

For actions on a message, `container.channel_id` and `container.message_ts` help identify the message containing the button. `message.thread_ts` indicates which thread the message belongs to, if any.

When updating a message with `chat.update`, you need the `channel` and `ts` of the exact message to update. Do not pass `thread_ts` instead of `ts` if you want to edit a reply. When posting a response into a thread, use the root `thread_ts` according to thread policy.

One message can be posted by a bot and interacted with by multiple users. Thus, the message ID identifies where the interaction occurred; `user.id` identifies the actor; `action_id` identifies the action type. These three pieces of information serve three different purposes and must never be mixed up.

If the message is ephemeral, `container.is_ephemeral` can indicate that. Consider the update/response limitations of ephemeral messages and their corresponding API methods. Do not assume every message context can be updated using the same method.

## Security and trusting data in the payload

A validly signed payload proves the request was signed by Slack and not modified after signing. It does not mean every value in the payload is authoritative business data or that the clicker is authorized to perform the action.

Principles:

- Verify the signature against the raw body before parsing.
- Check the timestamp to limit replay and prevent duplicate processing via separate idempotency.
- Verify `api_app_id` matches the expected Slack app.
- Verify workspace/enterprise context matches the installation and destination.
- Map `user.id` to an internal actor, then check permissions on the target object.
- Treat `value`, `private_metadata`, selected options, and input state as data requiring validation.
- Do not use channel names, usernames, or text labels as primary identifiers.
- Do not log the Signing Secret, bot token, `response_url`, `trigger_id`, or sensitive raw payloads.
- Limit request body size and the number of accepted actions/inputs.
- Never execute a state transition solely because the action ID is valid; check the latest state in the database.

`trigger_id` and `response_url` are capabilities that grant permission to act or respond for a limited time. If leaked via logs or traces, someone else could use them while still valid. Redact them before logging exceptions or request metadata.

## Preventing duplicate processing and handling concurrent clicks

Users may click a button multiple times, or Slack may resend a request if the endpoint fails to acknowledge on time. A `block_actions` payload must never be treated as a strictly once-delivered command.

You can build an internal idempotency key from verified context, such as:

- `api_app_id` and workspace/enterprise context.
- `user.id`.
- `action_id` and `action_ts` if present.
- `container.message_ts` or `view.id`.
- Validated business object ID.

This is a suggested key, not a standard Slack request ID applicable to every payload. Combine unique constraints with domain idempotency. For example, only one person can claim an open ticket; use conditional update statements so two concurrent clicks cannot both win.

If a command was already saved but Slack did not receive the acknowledgment, the request may be resent. The backend recognizes the existing command, avoids running business side effects again, and returns an appropriate acknowledgment.

## Testing `block_actions` payloads

Tests should cover multiple surfaces and element types, not just simple buttons.

| Scenario | Expected result |
|---|---|
| Button click from a message | Correctly reads `action_id`, `value`, `user.id`, channel, and message context |
| Message posted by bot, clicked by another user | Actor is `payload.user.id`, not `message.user` |
| `channel` object missing, `container` has channel ID | Uses valid context per schema and checks consistency |
| Enterprise installation without `team` object | Handles null `team.id` and uses enterprise context per installation |
| `api_app_id` does not match configured app | Rejects after verifying signature |
| Static select | Reads `selected_option.value` |
| Multi-select | Reads and validates each item in `selected_options` |
| User select | Distinguishes `selected_user` from actor `user.id` |
| Input block in modal | Correctly reads `view.state.values[block_id][action_id]` |
| Action without `value` | Handler does not assume value always exists |
| Payload with multiple actions | Iterates per schema; does not process only the first item if business logic requires more |
| `message.thread_ts` present | Keeps thread root and message timestamp separate |
| Ephemeral message | Handles per container type and corresponding API limits |
| Expired `trigger_id` | Does not reuse; reports appropriate modal-open error |
| Missing `response_url` | Uses an alternative response method if permissions and context allow |
| Raw body modified after signing | Signature verification fails |
| Repeated clicks or retry requests | Idempotency prevents duplicate state transitions |

Store sanitized fixtures for buttons, selects, modals, and enterprise contexts. Never use raw production payloads containing real user data as fixtures. Test the form-urlencoded parser separately to ensure the `payload` field is decoded accurately after signature verification.

## Pre-release checklist

- [ ] Endpoint accepts `application/x-www-form-urlencoded` for Interactivity.
- [ ] Slack signature is verified on the raw body before decoding the `payload` field.
- [ ] `api_app_id`, `team.id`, `enterprise.id`, and `is_enterprise_install` are validated against the installation.
- [ ] Actor is extracted from `user.id`, not confused with `message.user`.
- [ ] `channel`, `container`, and `message` are handled by surface type; fields may be missing.
- [ ] `message.ts`, `container.message_ts`, `message.thread_ts`, and `action_ts` are kept distinct.
- [ ] `action_id` handles routing; `block_id` locates the block; `value` is verified against source data.
- [ ] Select/input types properly read `selected_option`, `selected_options`, or `state.values`.
- [ ] `view` context is handled separately for modals; `private_metadata` holds no secrets.
- [ ] `trigger_id` is used immediately and not persisted for background processing.
- [ ] `response_url` is protected as a capability URL and not logged.
- [ ] Internal commands store only needed fields, with idempotency and audit logging.
- [ ] Business services verify permissions and state before executing actions.
- [ ] Fixtures and tests cover buttons, selects, modals, threads, enterprise, and repeated clicks.

## Conclusion

The `block_actions` payload provides context about the app, workspace/enterprise, clicker, action, and the message or view containing the interactive element. Use `api_app_id`, `team.id`, `enterprise.id`, and `is_enterprise_install` to identify the right installation; use `user.id` as the actor; use `action_id` to route handlers; use `container`/`message` or `view` to determine where the interaction occurred. Separate message timestamp from thread root and action timestamp, and read select/input data according to their schemas. In Java/Spring, verify the signature on the raw form body before parsing JSON, normalize the payload into an internal command, validate permissions and business state, and process idempotently. `trigger_id` and `response_url` are temporary capabilities to protect—not identifiers or long-term stored credentials.

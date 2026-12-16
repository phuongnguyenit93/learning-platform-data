# block_id, action_id, value, and identifying interactive components

Block Kit enables a Slack message to include interactive components such as buttons, select menus, date pickers, and overflow menus. When a user interacts, Slack sends a payload to the application's Request URL. The backend needs to know which block, which component, and which business object the action applies to. Three fields commonly used to link that information are `block_id`, `action_id`, and `value`.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses the Slack Web API, Slack SDK, and Block Kit to send alerts, route them to channels or threads, and receive actions from on-call responders. Interactive identifiers must be designed intentionally: `action_id` selects the handler, `block_id` identifies the UI context, and `value` carries compact reference data. They help the backend interpret the action, but they do not replace request verification, user authorization checks, or server-side business state lookups.

## 1. Three fields with distinct roles

| Field | Where is it placed? | Purpose | Example |
|---|---|---|---|
| `block_id` | On a Block Kit block | Identifies the block or UI region containing the interactive component | `incident.controls.v1` |
| `action_id` | On an interactive element inside a block | Identifies the specific action so the backend can dispatch to a handler | `incident.acknowledge.v1` |
| `value` | On certain interactive elements, such as a button | Carries a reference value when the user interacts | `inc_4821` |

You can remember them this way:

- `block_id` answers: which block in the message originated the interaction?
- `action_id` answers: which action did the user just trigger?
- `value` answers: which object or data does this action reference?

For example, an incident alert might have one block displaying incident info and another block holding two buttons. `block_id` can identify the button region; `action_id` distinguishes "acknowledge" from "mark resolved"; `value` holds the incident ID so the backend can look up the corresponding record.

These fields are UI identifiers and routing metadata. They are not channel IDs, message timestamps, user IDs, or credentials.

## 2. `block_id`: identifying a block within a message

`block_id` is a string identifying a block in Block Kit. When Slack sends an interaction payload, `block_id` tells the backend which block the interactive component belongs to. This is helpful when a message has multiple UI regions, multiple button groups, or multiple workflow steps.

Example:

~~~json
{
  "type": "section",
  "block_id": "incident.summary.v1",
  "text": {
    "type": "mrkdwn",
    "text": "*Incident INC-4821*\nDatabase connection failed."
  }
}
~~~

The summary block in the example has no interactive controls, yet it can still carry a `block_id` to identify the message structure. For blocks containing buttons, `block_id` appears in the action payload when a button is clicked.

Name `block_id` by the block's role and structure version, for example:

- `incident.summary.v1`
- `incident.controls.v1`
- `deployment.details.v1`
- `ticket.assignment.v2`

Meaningful names make reading logs and handling callbacks easier. Never put secrets or personal data into `block_id`. It is UI metadata echoed back in payloads, not a place to store business state.

Slack enforces a maximum length on `block_id` per the Block Kit schema and expects it to act as the block's identifier. When updating a message, generate a new `block_id` for the updated block version per Slack's Block Kit guidance, rather than reusing the same identifier across every render. Check the limits and schema rules of the block type in use when building formatters.

Under the current Block Kit schema, `block_id` is limited to 255 characters. Keep IDs short and stable, and avoid stuffing entire JSON objects or long business data into this field.

## 3. `action_id`: identifying the action on an interactive element

`action_id` is declared on interactive components such as buttons or select menus. When a user interacts, Slack sends `action_id` in the payload so the backend can determine which handler to run.

Example:

~~~json
{
  "type": "button",
  "action_id": "incident.acknowledge.v1",
  "text": {
    "type": "plain_text",
    "text": "Acknowledge"
  },
  "value": "inc_4821",
  "style": "primary"
}
~~~

Here:

- `text` is the display label for the user.
- `action_id` is the action key for the backend.
- `value` is the incident ID referenced by the button.

Do not use display text as the dispatch key. Labels can change due to localization, copy edits, or UI redesigns. `action_id` should remain stable around business meaning, such as `incident.acknowledge.v1`, so the backend can map it to the matching handler.

Example of two buttons with the same `value` but different `action_id` values:

~~~json
{
  "type": "actions",
  "block_id": "incident.controls.v1",
  "elements": [
    {
      "type": "button",
      "action_id": "incident.acknowledge.v1",
      "text": {
        "type": "plain_text",
        "text": "Acknowledge"
      },
      "value": "inc_4821",
      "style": "primary"
    },
    {
      "type": "button",
      "action_id": "incident.resolve.v1",
      "text": {
        "type": "plain_text",
        "text": "Mark resolved"
      },
      "value": "inc_4821",
      "style": "danger"
    }
  ]
}
~~~

One incident can support multiple actions. The backend relies on `action_id` to distinguish intent, then uses `value` and payload context to identify the target object.

Consider namespacing and versioning `action_id` when the callback contract might evolve. For instance, `incident.acknowledge.v1` helps the backend distinguish old and new handlers during a backward-compatible rollout. Avoid embedding full business state or user permissions inside `action_id`.

`action_id` has a maximum length of 255 characters in the Block Kit schema. Use short, unique keys sufficient to distinguish actions in your application's design.

## 4. `value`: reference data accompanying an action

For buttons, `value` is an optional string sent back by Slack in the interaction payload when the button is clicked. Applications commonly use `value` to send a short reference key such as a ticket, incident, or job ID.

A button's `value` has a maximum length of 2,000 characters. Even though the limit permits longer strings, send only a short reference key and look up the remaining data on the backend.

Example:

~~~json
{
  "type": "button",
  "action_id": "ticket.assign.v1",
  "text": {
    "type": "plain_text",
    "text": "Take ticket"
  },
  "value": "ticket_7392"
}
~~~

When the user clicks the button, the backend receives `value` `ticket_7392` and looks up the ticket in the database. The backend then verifies that the ticket still exists, is in a state that permits assignment, and that the clicking user is authorized to perform the action.

Never place access tokens, refresh tokens, webhook URLs, Signing Secrets, passwords, or sensitive data in `value`. Interaction payloads may be logged or passed through multiple processing layers; `value` is neither a secret store nor an authentication signature.

Never treat `value` as proof of user authorization. A user might click an old button after their permissions or the business state have changed. The backend must re-query the object and verify permissions at processing time.

For other components, user-selected data may reside in component-specific payload fields such as `selected_option`, `selected_options`, `selected_date`, or `state.values`. Do not assume every interactive element sends a `value` field like a button. Read payloads according to the exact component type and Slack schema.

## 5. Example of a message with complete identifiers

An alert message can have a summary block and an actions block as follows:

~~~json
{
  "text": "Incident INC-4821 needs an owner.",
  "blocks": [
    {
      "type": "section",
      "block_id": "incident.summary.v1",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident INC-4821*\nDatabase connection failed.\nSeverity: High"
      }
    },
    {
      "type": "actions",
      "block_id": "incident.controls.v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident.acknowledge.v1",
          "text": {
            "type": "plain_text",
            "text": "Acknowledge"
          },
          "value": "inc_4821",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "incident.resolve.v1",
          "text": {
            "type": "plain_text",
            "text": "Mark resolved"
          },
          "value": "inc_4821"
        }
      ]
    }
  ]
}
~~~

The identifier values can be read as:

| Component | `block_id` | `action_id` | `value` |
|---|---|---|---|
| Summary block | `incident.summary.v1` | None | None |
| Acknowledge button | `incident.controls.v1` | `incident.acknowledge.v1` | `inc_4821` |
| Mark resolved button | `incident.controls.v1` | `incident.resolve.v1` | `inc_4821` |

Message-level `text` serves as fallback content, keeping context available when blocks are not rendered in full. Button labels are UI elements; backend logic should rely on `action_id`.

## 6. How Slack delivers interaction payloads to the backend

To receive callbacks, the app must enable Interactivity and configure a Request URL pointing to the application's HTTPS endpoint. When a user clicks a button, Slack sends an HTTP POST to that endpoint. For Block Kit interactions, the request typically carries the JSON payload in a form parameter named `payload`; therefore, the endpoint must decode the form payload properly before processing.

A simplified `block_actions` payload may look like:

~~~json
{
  "type": "block_actions",
  "team": {
    "id": "T123456"
  },
  "user": {
    "id": "U123456"
  },
  "channel": {
    "id": "C123456"
  },
  "container": {
    "type": "message",
    "channel_id": "C123456",
    "message_ts": "1712345678.000200"
  },
  "message": {
    "ts": "1712345678.000200",
    "text": "Incident INC-4821 needs an owner."
  },
  "actions": [
    {
      "type": "button",
      "action_id": "incident.acknowledge.v1",
      "block_id": "incident.controls.v1",
      "value": "inc_4821",
      "action_ts": "1712345680.000300"
    }
  ]
}
~~~

Actual payloads may contain additional fields such as `trigger_id`, `response_url`, `state`, `message.blocks`, or metadata depending on the component type and context. For select menus, date pickers, and input blocks, selected values may live in dedicated fields instead of `value`. Map fields according to the schema of the specific interaction type.

The backend typically needs to combine these fields:

- `team.id` to identify the workspace/installation.
- `user.id` to identify who performed the action.
- `channel.id` and `container.message_ts` to identify the source message.
- `actions[].action_id` to dispatch the handler.
- `actions[].block_id` to identify the block containing the interaction.
- `actions[].value` if the component sends a value.
- `action_ts` or an appropriate request identifier to support auditing and deduplication.

Not every payload includes all of these fields. Perform null checks and validate the payload type before accessing fields. Do not use `channel` or `user` from the request as proof of permission; verify the request signature and look up the corresponding installation/record first.

## 7. Handling callbacks in Java/Spring

An interaction endpoint should execute fast steps:

1. Read the raw request body and verify the Slack signature and timestamp with the Signing Secret.
2. Decode the `payload` parameter and parse the JSON.
3. Validate the payload `type`, workspace, user, and action.
4. Dispatch `action_id` to an allowlisted handler.
5. Enqueue long-running business work onto a queue or worker.
6. Acknowledge the request promptly within Slack's required timeout.

Slack expects the endpoint to respond quickly, typically within about three seconds for interactions. If business processing takes longer, validate and durably record the work, return HTTP 200 ACK, and process asynchronously. Do not hold the request open while calling multiple internal services or waiting on slow database operations.

Illustrative controller structure:

~~~java
@RestController
public class SlackInteractionController {
    private final SlackInteractionVerifier verifier;
    private final SlackInteractionDispatcher dispatcher;

    public SlackInteractionController(
            SlackInteractionVerifier verifier,
            SlackInteractionDispatcher dispatcher) {
        this.verifier = verifier;
        this.dispatcher = dispatcher;
    }

    @PostMapping(
            path = "/integrations/slack/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(HttpServletRequest request) {
        SlackInteractionPayload payload = verifier.verifyAndParse(request);

        dispatcher.acceptForProcessing(payload);

        return ResponseEntity.ok().build();
    }
}
~~~

`SlackInteractionVerifier` and `SlackInteractionDispatcher` are illustrative internal components. The verifier must validate the signature on the original raw body before parsing or normalizing data. It must inspect the `X-Slack-Signature` and `X-Slack-Request-Timestamp` headers, compute the signature according to Slack's procedure, and reject requests with stale timestamps to mitigate replay risks. Do not verify by re-serializing parsed JSON because the resulting byte sequence may differ from the raw body Slack signed.

`acceptForProcessing` should persist the work quickly and durably, such as publishing to a queue or writing to an outbox. If the queue is unavailable, do not return a success ACK when the payload has not been persisted; handle the error per the endpoint's retry design and log safely.

## 8. Dispatching handlers by `action_id`

Avoid writing chains of `if/else` statements based on button text or `value`. Use `action_id` as the dispatch key and let each handler enforce its own business validation.

Concise example:

~~~java
public class SlackInteractionDispatcher {
    private final Map<String, SlackActionHandler> handlers;

    public SlackInteractionDispatcher(
            List<SlackActionHandler> handlerList) {
        this.handlers = handlerList.stream().collect(
                Collectors.toUnmodifiableMap(
                        SlackActionHandler::actionId,
                        Function.identity()));
    }

    public void dispatch(SlackInteractionPayload payload) {
        for (SlackAction action : payload.actions()) {
            SlackActionHandler handler = handlers.get(action.actionId());

            if (handler == null) {
                throw new UnsupportedSlackActionException(action.actionId());
            }

            handler.handle(payload, action);
        }
    }
}
~~~

`SlackInteractionPayload`, `SlackAction`, `SlackActionHandler`, and `UnsupportedSlackActionException` are illustrative internal types. Adapt them to the actual DTOs of the Slack SDK or JSON mapper in your project. Some payloads may carry a single action; some interaction types use dedicated state structures. Do not assume every payload has non-empty `actions`.

A handler for acknowledging an incident might look like:

~~~java
public class AcknowledgeIncidentHandler implements SlackActionHandler {
    private final IncidentService incidentService;

    @Override
    public String actionId() {
        return "incident.acknowledge.v1";
    }

    @Override
    public void handle(
            SlackInteractionPayload payload,
            SlackAction action) {
        String incidentId = action.value();

        incidentService.acknowledge(
                payload.teamId(),
                incidentId,
                payload.userId());
    }
}
~~~

`IncidentService` must look up the incident scoped by workspace, verify its current state, authenticate that the user is authorized to acknowledge it, and ensure the operation is not executed twice. `action_id` picks the handler; `value` provides only a reference; actual authorization is determined from server-side data and verified identity.

If an `action_id` is unsupported, log the sanitized action type and `block_id` for diagnostics. Never fall back to executing a broad-privilege default handler merely because the action was unrecognized.

## 9. Distinguishing UI identifiers from message and business identifiers

A Block Kit interaction typically carries several layers of identifiers. Do not use them interchangeably:

| Identifier | Meaning | Used to |
|---|---|---|
| `block_id` | Block identifier within a layout | Identify the UI region |
| `action_id` | Action identifier on a component | Dispatch logic |
| `value` | Reference value provided by the message | Look up a business object |
| `team_id` | Workspace originating the interaction | Select installation and data scope |
| `user_id` | Acting user | Check permissions and audit |
| `channel_id` | Channel containing the message | Identify Slack context |
| `message_ts` | Source message timestamp | Update message or identify thread |
| `thread_ts` | Root timestamp of the thread if any | Post replies in the right thread |
| `event_id` / `business_id` | Internal system identifier | Deduplicate and look up business records |

For example, `action_id` `incident.resolve.v1` does not tell you which incident to close. `value` `inc_4821` may indicate the incident, but it does not tell you who has permission to close it. `message_ts` identifies the UI message in Slack; it does not replace the incident key in the database. The backend must combine verified values with business records to decide the action.

## 10. Updating messages after user interaction

After processing succeeds, the application often updates the message to reflect the new state—for instance, replacing the "Acknowledge" button with a line reading "In progress by ...". When updating with `chat.update`, pass the source message's `channel` and `ts` from the payload or stored record, and rebuild `blocks` with updated identifiers.

Illustrative flow:

~~~mermaid
sequenceDiagram
    actor User as On-call engineer
    participant Slack
    participant App as Spring endpoint
    participant Queue
    participant Service as Incident service
    participant API as Slack Web API
    User->>Slack: Clicks Acknowledge button
    Slack->>App: block_actions payload
    App->>App: Verifies signature and parses payload
    App->>Queue: Durably enqueues job
    App-->>Slack: Fast HTTP 200 ACK
    Queue->>Service: Processes action_id and value
    Service->>Service: Checks permissions and incident state
    Service->>API: chat.update using channel and message_ts
    API-->>Slack: Updated message
~~~

When updating the layout, generate a new `block_id` per the new block version according to Slack's guidelines. You can keep `action_id` stable if the action's semantics have not changed; if the contract or business meaning changes, introduce a versioned `action_id` and maintain compatible handlers during rollout.

If a user clicks a button on an older message while the worker is updating it, the backend may receive an action belonging to an older version. Therefore, handlers must verify that the `action_id` is still supported and check current business state before acting. Never assume an action is still valid simply because its button remained visible.

## 11. Security and integrity of interaction data

Block Kit identifiers help the backend route requests, but they do not authenticate requests by themselves. The endpoint must verify the Slack signature and timestamp before trusting the payload. Next, validate:

- `team.id` belongs to an installed and active installation.
- `user.id` is a valid workspace user authorized to perform the action.
- `channel.id` and `message_ts` match the message or record expected by the application.
- `block_id` and `action_id` belong to the set of components published by the application.
- `value` is a valid, existing reference belonging to the right workspace.
- The business object is still in a state that permits the action.

Never put permissions such as `admin=true`, `approved=true`, or `role=owner` into `value` and trust them directly. Users cannot turn a button value into business privileges. The backend must fetch permissions from controlled data sources and verify them at processing time.

Do not place tokens or sensitive data in `block_id`, `action_id`, or `value`. Avoid embedding personal data in IDs that frequently appear in logs. Prefer short, opaque reference codes that resolve on the server.

## 12. Preventing duplicate processing and race conditions

Users may click a button multiple times, Slack may retry requests in certain conditions, or a worker may process the same payload multiple times due to queue retries. Handlers must be idempotent at the business level.

For example, when acknowledging an incident:

1. Look up the incident by `workspace_id` and incident ID.
2. Check its current status.
3. Use a transaction or conditional update to transition from `OPEN` to `ACKNOWLEDGED`.
4. If the incident was already claimed by someone else, return an appropriate result instead of overwriting the owner.
5. Persist an audit record for the accepted or rejected operation.
6. Update the Slack message to reflect the final state.

You can use `action_ts` combined with workspace, user, message, and action to assist callback identification, but do not rely solely on timestamps for deduplication. Internal idempotency keys should reflect the business operation, such as `incident_id + action_type + transition_version`. Database constraints or conditional updates prevent two workers from simultaneously claiming the same incident.

## 13. Testing `block_id`, `action_id`, and `value`

Decouple the formatter, parser, dispatcher, and handlers so they can be tested without a live Slack workspace. Cases to verify:

1. Each block has an appropriate `block_id` and is not confused across blocks in the same message.
2. Each interactive element has a stable, meaningful `action_id` within the allowlist.
3. Buttons send the expected `value` referencing the business object.
4. Callbacks return the right `block_id`, `action_id`, and `value` for the clicked button.
5. Select menus and date pickers are parsed from their component-specific fields rather than assuming `value` is always present.
6. Unsupported actions are rejected safely.
7. Callbacks with invalid signatures or stale timestamps are rejected.
8. When workspace, user, channel, and message do not match stored records, the handler performs no business changes.
9. Forged, nonexistent, or cross-workspace `value` entries are rejected.
10. Repeated clicks do not trigger duplicate business state transitions.
11. Older messages with previous `action_id` versions are handled per compatibility policy or clearly rejected.
12. The endpoint acknowledges quickly and long-running work runs asynchronously.
13. Logs do not contain tokens, Signing Secrets, or sensitive data.

Unit test example for dispatching:

~~~java
@Test
void routesAcknowledgeActionToItsHandler() {
    SlackActionHandler handler = mock(SlackActionHandler.class);
    when(handler.actionId()).thenReturn("incident.acknowledge.v1");

    SlackInteractionDispatcher dispatcher =
            new SlackInteractionDispatcher(List.of(handler));

    SlackInteractionPayload payload = payloadWithAction(
            "incident.acknowledge.v1",
            "incident.controls.v1",
            "inc_4821");

    dispatcher.dispatch(payload);

    verify(handler).handle(eq(payload), any(SlackAction.class));
}
~~~

This is an illustrative test for the internal dispatcher. Additional tests are needed for signature verification, user authorization, and database state updates. Final integration tests should run in a test workspace, private channel, and simulated incidents; never run actions against real production tickets or incidents.

## 14. Pre-release checklist for interactive Block Kit

- [ ] `block_id` clearly identifies blocks and is managed by layout version.
- [ ] `action_id` identifies the business action, independent of button label text.
- [ ] `value` carries only required reference IDs, without secrets or permissions.
- [ ] The backend parses payloads according to the exact component type and handles missing fields.
- [ ] Requests are verified via Slack signature on raw bodies and timestamps.
- [ ] `team`, `user`, `channel`, `message`, and business object are validated on the server.
- [ ] `action_id` is dispatched through an allowlist of handlers.
- [ ] Handlers verify permissions and latest state before mutating business data.
- [ ] Fast ACK and a queue/outbox are in place for long-running work.
- [ ] Idempotency prevents duplicate clicks and race conditions.
- [ ] When updating messages, `block_id` is updated for the new layout version.
- [ ] Valid callbacks, invalid-signature callbacks, forged values, and stale actions are tested.
- [ ] Logs never leak credentials or sensitive data.

`block_id`, `action_id`, and `value` cleanly bridge Block Kit UI with backend logic. By using `block_id` to identify UI regions, `action_id` to dispatch actions, and `value` to reference data, Java/Spring applications can handle interactions on the exact target object. Combined with signature verification, server-side authorization checks, fast ACKs, and idempotent processing, Slack buttons and menus become a reliable part of notification and operational workflows.

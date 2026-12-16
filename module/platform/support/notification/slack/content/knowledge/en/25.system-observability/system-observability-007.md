# Distinguishing Sent, Interacted, and Unproven User Read

A Slack notification system must accurately report what happened after a message is sent. A successful Slack API response proves Slack accepted the post operation; a reaction or button callback proves a specific interaction occurred; yet neither signal proves the recipient read the message. If a dashboard merges all three concepts into a single “delivered/received” status, operations may assume an alert was read when in reality only the send request succeeded.

In the SUPPORT_NOTIFICATION_SLACK module, model three distinct levels of evidence:

1. **Sent to Slack / provider accepted:** Slack confirmed the message posting operation succeeded.
2. **Interaction observed:** The application received a corresponding event or callback, such as a reaction, button click, or thread reply.
3. **No proof the user read it:** The system has no reliable signal confirming that the user opened and read the message.

The Slack Events API and Block Kit provide many interaction signals, but they are not universal read receipts. Therefore, statuses shown to operators must state accurately what the system actually observed. If the business requires confirmation that an alert was read or acknowledged, require an explicit confirmation action, such as an “Acknowledge” button, and record it as a user-initiated acknowledgement.

## 1. Three non-interchangeable levels of evidence

Separate questions about delivery results, interactions, and reading:

| Evidence level | Observed signal | What can be concluded | What cannot be concluded |
|---|---|---|---|
| Slack accepted the message | Web API returns `ok=true`; Incoming Webhook returns HTTP 200 with body `ok` | Slack accepted the message posting operation | The message rendered on every member's device |
| Interaction occurred | `block_actions`, `reaction_added`, thread reply, or other specific action | The actor performed the exact recorded interaction | The actor read the entire message or all recipients read it |
| Explicit acknowledgement | User clicked a confirmation button or ran a dedicated confirmation command | That actor actively confirmed per the action's defined meaning | All recipients read or understood the content |
| No interaction signal | No related event/callback received yet | The system has not observed any interaction yet | The user has not read the message |

A successful request is evidence only at the provider layer. A callback is evidence only for that specific action. Never promote `ACCEPTED` to `READ` simply because a message received a reaction or someone replied in the channel.

Likewise, never infer that users have not read a message simply because no event arrived. Users can read a message in Slack without clicking buttons, adding reactions, or replying. Slack does not provide bots with a general read receipt to verify that.

## 2. Understanding Slack success responses accurately

### Slack Web API

With `chat.postMessage`, a successful response typically contains `ok=true` and message fields such as `channel` and `ts`. The application can store these two fields to reference the message:

~~~json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1797142800.000100",
  "message": {
    "text": "Production deployment completed"
  }
}
~~~

This response indicates that the Slack API accepted the message posting operation and returned a message identifier. It does not prove members opened the channel, devices rendered the message, or recipients read the content.

In code, transition the delivery to accepted only after verifying `ok=true`. Store `channel` and `ts` verbatim as returned; do not synthesize timestamps or substitute the application's local clock.

### Incoming Webhooks

Incoming Webhooks typically confirm success with HTTP 200 and plain text body `ok`. Webhooks do not return the `channel` and `ts` pair like `chat.postMessage`.

Accordingly, for webhooks you can record `provider_accepted=true` or status `ACCEPTED_BY_SLACK`, without fabricating message references. If the business needs to reconcile specific messages or attach interactions to a message, the Web API may be more suitable because `chat.postMessage` returns channel and timestamp.

### HTTP 200 does not guarantee API success

For the Web API, inspect the response body as well. Slack can return HTTP 200 with JSON having `ok=false` and `error` containing an error code. Do not mark accepted based solely on HTTP status.

For Incoming Webhooks, verify both status and body per the webhook protocol. An HTTP success response from a reverse proxy or a body other than `ok` is not sufficient evidence that the provider accepted the message.

## 3. Designing delivery states without implying user read

Delivery states should reflect the provider delivery lifecycle. Do not mix interaction states into the same enum:

~~~java
public enum DeliveryStatus {
    PENDING,
    SENDING,
    ACCEPTED_BY_SLACK,
    RETRY_SCHEDULED,
    FAILED,
    UNKNOWN
}

public enum InteractionType {
    BUTTON_ACTION,
    REACTION_ADDED,
    THREAD_REPLY,
    SLASH_COMMAND,
    EXPLICIT_ACKNOWLEDGEMENT
}
~~~

Meanings:

- `PENDING`: delivery is waiting for a worker.
- `SENDING`: a worker claimed it and is executing the request.
- `ACCEPTED_BY_SLACK`: Slack confirmed the message posting operation succeeded.
- `RETRY_SCHEDULED`: the attempt can be retried according to policy.
- `FAILED`: the error is classified as non-retryable or retry limits are exhausted.
- `UNKNOWN`: the request may have reached Slack, yet the app received no deterministic result.

`InteractionType` is a separate observation category, not a delivery status. One delivery can be accepted by Slack and later accumulate one or more recorded interactions. A single message can receive multiple reactions or multiple button actions; each interaction needs its own record.

Do not add a `READ` enum value to delivery just to make dashboards look complete. If the app supports explicit acknowledgement, persist it as a distinct interaction record with actor and timestamp.

## 4. Data model for delivery and interaction

A model can consist of three tables: notification delivery, provider attempt, and interaction observation. The SQL example below uses PostgreSQL syntax:

~~~sql
CREATE TABLE slack_notification_delivery (
    id UUID PRIMARY KEY,
    event_id VARCHAR(120),
    workspace_key VARCHAR(120) NOT NULL,
    destination_key VARCHAR(120) NOT NULL,
    provider_method VARCHAR(80) NOT NULL,
    delivery_status VARCHAR(32) NOT NULL,
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE slack_delivery_attempt (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL
        REFERENCES slack_notification_delivery(id),
    attempt_no INTEGER NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    http_status INTEGER,
    provider_error_code VARCHAR(160),
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, attempt_no)
);

CREATE TABLE slack_interaction_observation (
    id UUID PRIMARY KEY,
    delivery_id UUID
        REFERENCES slack_notification_delivery(id),
    source_event_id VARCHAR(120),
    interaction_key VARCHAR(180) NOT NULL,
    interaction_type VARCHAR(40) NOT NULL,
    workspace_key VARCHAR(120) NOT NULL,
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    actor_key VARCHAR(120),
    action_id VARCHAR(120),
    observed_at TIMESTAMPTZ NOT NULL,
    safe_details JSONB,
    UNIQUE (workspace_key, interaction_key)
);
~~~

Key points:

- Delivery stores the outcome of sending to Slack.
- Attempt stores history for each provider call.
- Interaction observation stores subsequent signals arriving from Slack.
- `slack_message_ts` is stored as a string to preserve Slack's timestamp format.
- The unique constraint on interaction key prevents redeliveries from creating duplicate interaction records. For Events API, the key can be based on `event_id`; for Block Kit callbacks, use a payload-stable key such as `action_ts` combined with action, actor, and message/operation reference.
- `source_event_id` can be NULL for interactive callbacks without an Events API event ID; `interaction_key` must always be present for deduplication.
- `delivery_id` on interactions can be nullable because not every event maps back to a specific delivery.

If an app is installed across multiple workspaces, scope event keys appropriately to the installation model. Here `workspace_key` is a resolved internal key, not an arbitrary input used to pick credentials.

Do not delete attempt history when a delivery succeeds. If the first attempt timed out and the second attempt was accepted by Slack, that history explains why duplicate-message risk may exist.

## 5. Linking interactions to sent messages

With the Web API, `chat.postMessage` returns `channel` and `ts`. Store that pair with the delivery so subsequent interaction events can be matched.

A `reaction_added` event typically carries the reaction, user, and reacted item. If the item is a message, the app can use the item's channel and timestamp to find the corresponding delivery.

A Block Kit action callback carries message/container details and action details. Use the message reference fields provided by Slack for that exact payload type to link callbacks to messages. Do not assume all callback types share the same shape.

With Incoming Webhooks, responses do not return a message timestamp. If reliable interaction correlation is needed, consider the Web API or include an application-managed opaque reference in the message. That reference only assists correlation; it is not a credential and must not be treated as proof of authorization.

Lookup example:

~~~sql
SELECT id
FROM slack_notification_delivery
WHERE workspace_key = :workspace_key
  AND slack_channel_id = :channel_id
  AND slack_message_ts = :message_ts;
~~~

If no delivery is found, you can still store the interaction as an unlinked observation. Do not drop events just because the message is missing from the delivery table: the interaction might belong to a message posted by a user or another app.

Do not correlate using `channel_id` alone. A channel can hold thousands of messages. Only the workspace/channel/message timestamp tuple or a specific correlation reference uniquely identifies a message.

## 6. Which signals actually prove interaction?

Different events and callbacks prove different actions:

| Signal | What can be recorded | What should not be inferred |
|---|---|---|
| `block_actions` | An actor triggered an action in Block Kit | The actor read the entire message |
| `reaction_added` | An actor added a reaction to an item | The actor read or understood the content |
| `reaction_removed` | An actor removed a reaction | The actor has not read the message |
| Thread reply / message event in thread | A new message appeared in the thread | Every member in the thread read the root message |
| Slash command | An actor sent a command to the Slack app | The actor read a specific alert, unless the command is designed as an acknowledgement with a valid reference |
| Shortcut | An actor invoked a shortcut | The actor acknowledged an incident |
| `app_home_opened` | An actor opened App Home | The actor read messages in a channel |
| `message_changed` | A message was edited | Recipients saw the updated version |

Events prove that an action occurred inside Slack. The business meaning of the action depends on how the app designed the action and what the user saw.

For example, a team might agree that the `eyes` reaction means “seen”, yet that is an internal convention. The system only proves the actor added the `eyes` reaction; it cannot prove the person carefully read or understood the content. If using such a convention, label it explicitly `ACK_BY_REACTION` and document that it is a process-based acknowledgement, not a Slack read receipt.

## 7. To know users took ownership, design an explicit acknowledgement

For critical alerts, a Block Kit button such as “Acknowledge” provides clearer evidence than casual reactions. Even then, it only proves the actor actively clicked the button.

A message can include a button like this:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident INC-9001*\nProduction API is returning 5xx errors. Please investigate."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_ack_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {
            "type": "plain_text",
            "text": "Acknowledge"
          },
          "value": "opaque-operation-reference"
        }
      ]
    }
  ]
}
~~~

The `value` field should be an opaque reference pointing to a server-side operation record, never embedding tokens, sensitive data, or permissions. When the callback arrives:

1. Verify the Slack request signature against the raw body.
2. Resolve the exact installation and workspace.
3. Identify the actor from the callback.
4. Look up the operation/delivery via the reference.
5. Check whether the actor is authorized to acknowledge that alert.
6. Verify the operation is still valid and has not already been processed in a non-repeatable way.
7. Record the acknowledgement with a transaction and idempotency key.
8. Return the interaction response quickly per Slack's contract.

An acknowledgement table can store:

~~~sql
CREATE TABLE slack_notification_ack (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL
        REFERENCES slack_notification_delivery(id),
    workspace_key VARCHAR(120) NOT NULL,
    actor_key VARCHAR(120) NOT NULL,
    acknowledgement_type VARCHAR(40) NOT NULL,
    interaction_key VARCHAR(180) NOT NULL,
    acknowledged_at TIMESTAMPTZ NOT NULL,
    UNIQUE (delivery_id, actor_key, acknowledgement_type),
    UNIQUE (workspace_key, interaction_key)
);
~~~

Unique constraints on delivery/actor/type prevent repeated clicks by the same user from creating duplicate acknowledgements. If your workflow needs to record multiple confirmations or state changes, use a separate event history rather than overwriting records.

Do not display “read” when a user clicks “Acknowledge”. Display “acknowledged by [actor] at [time]”. Precise wording lets operators know exactly what evidence they have.

## 8. Multiple people can interact with a single message

Messages in a channel are usually sent to a group of people. One member interacting does not prove the rest of the members saw it.

Therefore, do not store a single boolean `interacted=true` on a delivery when the business needs to know who interacted. Store per-actor observations:

| Delivery | Actor | Observation | Time |
|---|---|---|---|
| D-100 | U-01 | `BUTTON_ACTION:ack_incident` | 10:05 |
| D-100 | U-02 | `REACTION_ADDED:eyes` | 10:07 |
| D-100 | U-03 | No observation yet | — |

The last row means “no interaction has been recorded for U-03 yet.” It does not mean U-03 has not read the message.

If an alert needs one on-call responder to confirm, policy can treat an acknowledgement by one eligible actor as complete. If multiple people or a specific group are required, define explicit quorums/required roles. Never treat total reaction count as the number of readers.

Metrics can be separated as:

- `slack_notification_interactions_total`: total valid interaction events.
- `slack_notification_acknowledgements_total`: valid business acknowledgements.
- `slack_notification_ack_actors`: distinct actors who confirmed within a time window or delivery.
- `slack_notification_pending_acknowledgements`: deliveries still missing required acknowledgement per policy.

Do not create a `users_read` metric when the system lacks reliable read receipts.

## 9. Measuring time from send to interaction

For messages with clear correlation, you can measure the time from when Slack accepted the message until an interaction arrives. Compute this only when both timestamps are recorded and belong to the same delivery:

\[
interaction\_latency = observed\_at - accepted\_at
\]

For explicit acknowledgements:

\[
ack\_latency = acknowledged\_at - accepted\_at
\]

These metrics measure response time to an observed interaction. They do not measure time to user read because the read time is unobserved. In some cases a callback is processed before the sending worker finishes committing `accepted_at`, so the observation arrives ahead of the delivery record. Store unlinked observations and reconcile later; compute latency only when both timestamps share a consistent reference frame and valid ordering. If a reliable start timestamp cannot be determined, leave latency unset instead of producing negative numbers or guesses.

Example:

- Slack accepts the message at 10:00.
- Someone clicks “Acknowledge” at 10:04.
- `ack_latency = 4 minutes`.

Dashboards can report “time to first acknowledgement: 4 minutes.” They should not report “user read after 4 minutes.”

With multiple actors, you can measure time to first acknowledgement, time to reach quorum, or ratio of deliveries acknowledged before deadline. Every metric must state its denominator, actor scope, and completion criteria.

## 10. Structured logging to trace evidence

Structured logs link send requests, Slack responses, and interaction events. A log record can contain fields such as:

- `delivery_id`: internal delivery identifier.
- `attempt_no`: provider call attempt number.
- `provider`: slack.
- `method`: `chat.postMessage` or `incoming_webhook`.
- `workspace_key` and `destination_key`: resolved internal keys.
- `slack_channel_id` and `slack_message_ts`: when returned by the provider.
- `delivery_status`: current delivery status.
- `event_id`: inbound event ID, if applicable.
- `interaction_type`, `action_id`, `actor_key`: for interactions.
- `correlation_id` and `trace_id`: link steps across the system.
- `duration_ms`, `http_status`, `provider_error_code`: diagnostics.

Example log when accepted by Slack:

~~~json
{
  "event": "slack_delivery_accepted",
  "delivery_id": "del-100",
  "attempt_no": 1,
  "provider": "slack",
  "method": "chat.postMessage",
  "workspace_key": "ops-prod",
  "destination_key": "INCIDENT_ALERTS",
  "slack_channel_id": "C0123456789",
  "slack_message_ts": "1797142800.000100",
  "delivery_status": "ACCEPTED_BY_SLACK",
  "duration_ms": 184,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Example interaction log:

~~~json
{
  "event": "slack_interaction_observed",
  "delivery_id": "del-100",
  "interaction_type": "EXPLICIT_ACKNOWLEDGEMENT",
  "action_id": "ack_incident",
  "actor_key": "actor-482",
  "slack_event_id": "Ev123ABC456",
  "observed_at": "2026-12-13T10:04:00Z",
  "correlation_id": "del-100"
}
~~~

The second log proves an acknowledgement event was recorded. Do not add a `read=true` field. Mask tokens, Signing Secrets, Incoming Webhook URLs, `response_url`, `trigger_id`, raw payloads, and message contents carrying sensitive data.

Use internal or pseudonymous actor keys in logs and metrics when real names are unnecessary. Resolve real actor identities only when operators are authorized and have a business need.

## 11. Metrics for deliveries, interactions, and acknowledgements

Metrics should measure each stage rather than collapsing everything into `slack_messages_sent_total`.

Suggested metric set:

| Metric | Type | Meaning |
|---|---|---|
| `slack_delivery_attempts_total` | Counter | Calls to the Slack provider |
| `slack_delivery_accepted_total` | Counter | Deliveries confirmed accepted by Slack |
| `slack_delivery_failures_total` | Counter | Deliveries transitioning to `FAILED` |
| `slack_delivery_unknown_total` | Counter | Undetermined outcomes after timeout or transport error |
| `slack_delivery_duration_seconds` | Histogram | Time from request start to result |
| `slack_delivery_queue_age_seconds` | Gauge/Histogram | Age of work waiting to be processed |
| `slack_retry_scheduled_total` | Counter | Scheduled retries |
| `slack_rate_limited_total` | Counter | Times Slack returned HTTP 429 |
| `slack_interactions_observed_total` | Counter | Verified and recorded interaction events |
| `slack_acknowledgements_total` | Counter | Valid business acknowledgements |
| `slack_ack_latency_seconds` | Histogram | Time from provider accepted to acknowledgement |
| `slack_events_deduplicated_total` | Counter | Duplicate inbound events dropped by idempotency |

Metric definitions must be clear on units. `delivery_accepted_total` counts distinct accepted deliveries; `delivery_attempts_total` counts request attempts; `delivery_failures_total` counts deliveries finally moving to `FAILED`, not every failed attempt. If you need to track failed attempts, add a separate counter `slack_delivery_attempt_failures_total`. If a delivery retries three times and succeeds, it is one accepted delivery, three attempts, and zero failed deliveries.

Do not use high-cardinality labels like `event_id`, `delivery_id`, `actor_id`, `message_ts`, or raw channel IDs. Those values belong in logs/traces or database tables. Metric labels should use small sets like `provider_method`, `outcome`, `error_category`, `environment`, and logical destination class.

## 12. Spring Boot example with Micrometer

An adapter can record counters and timers around provider calls:

~~~java
@Component
public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void accepted(
            String method,
            String destinationClass,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.accepted",
                "method", method,
                "destination", destinationClass)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "accepted"));
    }

    public void failed(
            String method,
            String errorCategory,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.failures",
                "method", method,
                "error_category", errorCategory)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "failed"));
    }

    public void unknown(
            String method,
            String reason,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.unknown",
                "method", method,
                "reason", reason)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "unknown"));
    }
}
~~~

Micrometer metric names are converted according to the registry/exporter. Keep naming conventions uniform and avoid building tags from unvalidated request data.

Adapter using the metrics:

~~~java
public DeliveryResult send(SlackMessageCommand command) {
    Timer.Sample sample = metrics.start();

    try {
        SlackResponse response = slackClient.send(command);

        if (response.accepted()) {
            metrics.accepted(
                    command.methodName(),
                    command.destinationClass(),
                    sample);
            return DeliveryResult.accepted(response);
        }

        metrics.failed(
                command.methodName(),
                response.errorCategory(),
                sample);
        return DeliveryResult.rejected(response);
    } catch (TimeoutException exception) {
        metrics.unknown(
                command.methodName(),
                "transport_timeout",
                sample);
        return DeliveryResult.unknown();
    }
}
~~~

This is an illustrative internal API. In a real implementation, distinguish timeouts before sending from timeouts after the request may have reached Slack; the latter must be `UNKNOWN`, not collapsed into definite `FAILED`. If metrics methods can be reached across multiple branches, guarantee each sample is stopped only once.

The interaction listener records separate metrics after verifying the request and deduplicating the event:

~~~java
public void recordInteraction(
        VerifiedSlackInteraction interaction) {
    registry.counter(
            "slack.interactions.observed",
            "type", interaction.type().name())
        .increment();
}
~~~

Increment the counter only after the request is verified and the event is accepted into the inbox. For duplicate events, increment a dedicated `slack.events.deduplicated` counter without incrementing `interactions_observed` as if it were a new interaction.

## 13. Distributed tracing across queue and Slack adapter

A notification typically traverses several components:

1. Domain event occurs.
2. Scheduler or service creates the notification.
3. Outbox/queue holds the work.
4. Worker claims the delivery.
5. Slack adapter calls the Web API or webhook.
6. Slack accepts the message or returns an error.
7. Events API/Socket Mode sends back interaction events.
8. Interaction handler updates observation/acknowledgement.

Use OpenTelemetry to create spans for internal steps and propagate trace context across message queues. Spans can be named:

- `notification.create`
- `notification.outbox.publish`
- `notification.delivery.claim`
- `slack.chat.postMessage`
- `slack.incoming_webhook`
- `slack.interaction.receive`
- `notification.acknowledgement.record`

Slack does not automatically continue your application's W3C trace context across every message and event. Do not assume inbound callbacks carry the outbound send's `traceparent`. Connect outbound and inbound flows via `delivery_id`, `channel + ts`, `operation_reference`, or an application-managed opaque correlation ID.

If a correlation ID is needed in Block Kit, place a random operation reference in `value` and resolve it against the database. Never embed secrets or permissions in the reference. If using message metadata, verify the method and API capabilities in use; do not assume Incoming Webhooks share the same response/reference capabilities as the Web API.

Trace attributes must not contain raw payloads, bot tokens, webhook URLs, user emails, or sensitive message text. Use logical destination keys and error categories.

## 14. Dashboards should present the funnel with precise language

A useful operations dashboard can be split into three sections:

**Provider delivery**

- Queued deliveries.
- Requests in flight.
- Deliveries accepted by Slack.
- Failed deliveries and undetermined outcomes.
- Retry counts and HTTP 429s.
- Queue age and time to provider acceptance.

**Observed interactions**

- Button actions.
- Reactions.
- Related thread replies.
- Explicit acknowledgements.
- Time to first acknowledgement.
- Deliveries still awaiting acknowledgement per policy.

**Evidence boundaries**

- Slack accepted does not mean recipients saw the message.
- No interaction does not mean unread.
- One actor's interaction does not represent everyone in the channel.
- Acknowledgements are meaningful only according to the defined action and policy.

UI label examples:

| Display this | Avoid displaying |
|---|---|
| Accepted by Slack | Reached everyone |
| Reaction recorded | Read |
| Acknowledged by actor A | Read by actor A |
| No interaction recorded | Unread |
| Not acknowledged before deadline | Recipients ignored |
| Delivery outcome unknown | Definitely failed |

If operators need to know whether someone took ownership of an alert, display acknowledgement status by actor/role/deadline. Never substitute a fabricated “read rate” metric.

## 15. Setting SLOs for what the system actually controls

SLOs should rest on provider acceptance, processing latency, and business acknowledgements when present. Avoid an SLO like “99% of users read the message within five minutes” because the system cannot observe universal read receipts.

Examples:

| SLO | Definition | Measurable? |
|---|---|---|
| Provider acceptance success | Ratio of eligible deliveries confirmed by Slack | Yes |
| Queue processing latency | Time from enqueue to send start | Yes |
| Provider response latency | Time from request start to Slack response | Yes |
| Explicit acknowledgement within deadline | Ratio of ACK-required alerts confirmed by an authorized actor before deadline | Yes, if an ACK flow exists |
| User read rate | Percentage of users who read the message | Not reliably measurable via universal Slack read receipts |

Internal SLO examples:

- 99% of eligible deliveries receive a deterministic provider outcome within 30 seconds.
- 95% of deliveries start worker processing within 10 seconds of enqueue.
- 95% of critical alerts receive an acknowledgement from an on-call actor within 5 minutes.

These are illustrative targets, not guarantees backed by Slack. Clearly specify message types, workspaces, on-call schedules, maintenance windows, and handling of `UNKNOWN` deliveries.

For acknowledgement SLOs, the denominator includes only alerts that explicitly require an ACK. Do not include routine informational messages as if all of them require user confirmation.

## 16. Alerting on delivery errors and overdue acknowledgements

Alerts should fire on actionable conditions:

- Queue age exceeds threshold.
- Provider acceptance rate drops.
- `UNKNOWN` outcomes rise.
- HTTP 429s spike abnormally.
- Tokens revoked or app missing scopes.
- Events API callbacks repeatedly retrying due to slow endpoints.
- Critical alerts still unacknowledged when the deadline expires.

An alert saying “nobody read Slack” cannot be proved with this data. If the business needs an on-call responder to take ownership, alert on “no valid acknowledgement” and trigger an alternate escalation route past the deadline.

Example escalation policy:

1. Send alert to the on-call channel.
2. Wait for acknowledgement from an actor with the right role within the deadline.
3. If no ACK arrives, send a reminder or route to the backup responder.
4. Log each escalation step and its outcome.
5. If the Slack delivery is `UNKNOWN`, reconcile before resending to avoid spam.

Do not automatically retry or resend messages simply because no interaction occurred. Recipients may have read the message without reacting; repeated sends create noise. Retries should only be driven by delivery failures or a defined escalation policy.

## 17. Handling duplicates and late events in observability

The Events API may retry the same event. For such payloads, the interaction listener verifies the request, extracts `event_id`, and writes to an inbox with a unique constraint before updating metrics or business state. Block Kit interactive callbacks do not always include an `event_id`; use a payload-stable interaction key such as `action_ts` combined with action ID, actor, and message/operation reference. Beyond redelivery deduplication, business acknowledgements also need a unique key by delivery/actor/type to block intentional repeated clicks.

Processing flow:

~~~mermaid
flowchart TD
    A[Slack event or interaction callback] --> B[Verify request]
    B -->|Invalid| C[Reject and audit safely]
    B -->|Valid| D[Derive event or interaction key]
    D --> E[Insert inbox with unique key]
    E -->|Duplicate| F[ACK duplicate; do not repeat effects]
    E -->|New event| G[Resolve message/delivery reference]
    G --> H[Store interaction observation]
    H --> I[Update acknowledgement policy if applicable]
    I --> J[Emit metrics and structured log]
~~~

Record interactions only after the event is verified and deduplicated. If an event arrives late, store `observed_at` and the Slack-provided business timestamp if applicable; do not overwrite a newer acknowledgement with an older event.

An event may fail to link to a delivery because the message came from an Incoming Webhook, the reference expired, or the message belongs to another app. Store it as an unlinked observation and preserve diagnostics for investigation. Do not arbitrarily attach it to the most recent delivery in that channel.

## 18. Testing states and evidence interpretation

Key tests must prove the system never infers beyond what the data shows:

1. Web API `ok=true` with channel/ts: delivery transitions to `ACCEPTED_BY_SLACK`, message reference persisted.
2. Incoming Webhook HTTP 200 body `ok`: delivery accepted without fabricating channel/ts.
3. Web API HTTP 200 with `ok=false`: not marked accepted.
4. Timeout after request may have reached Slack: status `UNKNOWN`, neither failed nor sent asserted.
5. Valid `block_actions`: records actor's button action, records no read receipt.
6. `reaction_added`: persists reaction and actor, does not convert to `READ`.
7. Thread reply: records reply, does not infer every member read the root message.
8. `app_home_opened`: records App Home open, not treated as channel message read.
9. Duplicate Events API `event_id` or duplicate interactive `interaction_key`: only one interaction observation created per delivery.
10. Late-arriving event: does not overwrite newer acknowledgement or state.
11. Single actor ACK: only that actor is recorded; does not increment channel-wide read counts.
12. Multi-actor ACK: quorum/policy applied accurately.
13. No interaction yet: UI shows “no interaction recorded”, not “unread”.
14. No ACK by deadline: triggers escalation per policy without infinite resends.
15. Metric labels contain no event ID, user ID, message timestamp, or token.
16. Logs/traces contain no Signing Secret, bot token, webhook URL, response URL, or sensitive raw payload.

Use a mock Slack client and scrubbed payload fixtures. Use database integration tests to verify unique constraints, delivery/message correlation, and event deduplication.

## 19. Implementation checklist

- [ ] Separate delivery state from interaction observations.
- [ ] Web API `ok=true` is interpreted as Slack accepting the message posting operation.
- [ ] Incoming Webhooks are marked accepted only when HTTP 200 and body confirm `ok`.
- [ ] Provider acceptance is never called proof that the message appeared on devices.
- [ ] Save channel/ts when returned by Web API; never fabricate references for webhooks.
- [ ] Link interactions using workspace, channel, and message timestamp or operation reference.
- [ ] Deduplicate Events API by `event_id`; deduplicate interactive callbacks by payload-appropriate interaction key and unique constraint.
- [ ] `block_actions`, reactions, and thread replies are interpreted strictly as their actual actions.
- [ ] Never infer read receipts from reactions, replies, or App Home opens.
- [ ] When ownership confirmation is needed, provide an explicit acknowledgement action.
- [ ] Record actor, timestamp, and acknowledgement type.
- [ ] Never treat one actor's interaction as representative of the entire channel.
- [ ] Metrics distinguish attempts, accepted deliveries, interactions, and acknowledgements.
- [ ] Metric labels avoid high-cardinality identifiers.
- [ ] Logs and traces include correlation IDs without credentials or sensitive payloads.
- [ ] Dashboards use “no interaction recorded” rather than “unread”.
- [ ] SLOs measure only provider acceptance, latency, and observable acknowledgements.
- [ ] Escalation relies on acknowledgement deadlines, not unproven read rates.
- [ ] Duplicate, timeout, late event, and multi-actor cases are tested.

Slack accepting a message, a user interacting, and a user reading are three distinct events. Good observability preserves that boundary: store provider responses as proof of delivery to Slack, store callbacks/events as proof of specific actions, and state explicitly when the system lacks proof of reading. When confirmation of alert ownership is required, design an explicit acknowledgement and measure response time to that acknowledgement.

## Slack references

- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Block Kit interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Events API](https://docs.slack.dev/apis/events-api/)
- [reaction_added event](https://docs.slack.dev/reference/events/reaction_added/)
- [Java Slack SDK Events API guide](https://docs.slack.dev/tools/java-slack-sdk/guides/events-api/)
